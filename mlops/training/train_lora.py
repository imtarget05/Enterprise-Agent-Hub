import json
import os
import sys
import math
from pathlib import Path
from typing import Dict, Optional

import yaml
import torch
import mlflow
import numpy as np
from datasets import Dataset, load_dataset
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    HfArgumentParser,
    TrainingArguments,
    set_seed,
)
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training, PeftModel
from trl import SFTTrainer, DataCollatorForCompletionOnlyLM
import bitsandbytes as bnb
from accelerate import Accelerator

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tracking.mlflow_setup import setup_mlflow, log_model_to_registry


def load_config(config_path: str) -> Dict:
    with open(config_path, "r") as f:
        config = yaml.safe_load(f)
    return config


def create_bnb_config(config: Dict) -> BitsAndBytesConfig:
    qconfig = config.get("quantization", {})
    return BitsAndBytesConfig(
        load_in_4bit=qconfig.get("load_in_4bit", True),
        bnb_4bit_quant_type=qconfig.get("bnb_4bit_quant_type", "nf4"),
        bnb_4bit_compute_dtype=torch.bfloat16 if qconfig.get("bnb_4bit_compute_dtype") == "bfloat16" else torch.float16,
        bnb_4bit_use_double_quant=qconfig.get("bnb_4bit_use_double_quant", True),
    )


def create_lora_config(config: Dict) -> LoraConfig:
    lconfig = config.get("lora", {})
    return LoraConfig(
        r=lconfig.get("rank", 16),
        lora_alpha=lconfig.get("alpha", 32),
        lora_dropout=lconfig.get("dropout", 0.05),
        target_modules=lconfig.get("target_modules"),
        bias=lconfig.get("bias", "none"),
        task_type=lconfig.get("task_type", "CAUSAL_LM"),
    )


def load_model_and_tokenizer(config: Dict):
    mconfig = config.get("model", {})
    model_name = mconfig.get("name", "Qwen/Qwen2.5-7B-Instruct")

    tokenizer = AutoTokenizer.from_pretrained(
        model_name,
        trust_remote_code=mconfig.get("trust_remote_code", True),
        padding_side="right",
    )

    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
        tokenizer.pad_token_id = tokenizer.eos_token_id

    bnb_config = create_bnb_config(config)

    model = AutoModelForCausalLM.from_pretrained(
        model_name,
        quantization_config=bnb_config,
        device_map="auto",
        trust_remote_code=mconfig.get("trust_remote_code", True),
        torch_dtype=torch.bfloat16,
        use_flash_attention_2=mconfig.get("use_flash_attention", True),
    )

    model = prepare_model_for_kbit_training(model)
    model.config.use_cache = False

    lora_config = create_lora_config(config)
    model = get_peft_model(model, lora_config)

    model.print_trainable_parameters()

    return model, tokenizer


def format_chat_template(example: Dict) -> Dict:
    messages = []
    instruction = example.get("instruction", "")
    input_text = example.get("input", "")
    output = example.get("output", "")

    user_content = instruction
    if input_text:
        user_content += f"\n\n{input_text}"

    messages.append({"role": "user", "content": user_content})
    messages.append({"role": "assistant", "content": output})
    return {"messages": messages}


def load_datasets(config: Dict, tokenizer):
    dconfig = config.get("dataset", {})
    base = Path(__file__).resolve().parent.parent

    train_path = base / dconfig.get("train_path", "data/processed/ner_data.jsonl")
    eval_path = base / dconfig.get("eval_path", "data/processed/labeled_data.jsonl")

    all_data = []
    if train_path.exists():
        with open(train_path, "r") as f:
            for line in f:
                if line.strip():
                    all_data.append(json.loads(line))
    else:
        raise FileNotFoundError(f"Training data not found: {train_path}")

    np.random.seed(42)
    np.random.shuffle(all_data)

    split_ratio = dconfig.get("train_split_ratio", 0.9)
    split_idx = int(len(all_data) * split_ratio)
    train_data = all_data[:split_idx]
    eval_data = all_data[split_idx:] if split_idx < len(all_data) else all_data[:1]

    max_train = dconfig.get("max_train_samples")
    max_eval = dconfig.get("max_eval_samples")
    if max_train:
        train_data = train_data[:max_train]
    if max_eval:
        eval_data = eval_data[:max_eval]

    train_dataset = Dataset.from_list(train_data)
    eval_dataset = Dataset.from_list(eval_data)

    train_dataset = train_dataset.map(format_chat_template)
    eval_dataset = eval_dataset.map(format_chat_template)

    def tokenize_fn(examples):
        texts = tokenizer.apply_chat_template(
            examples["messages"],
            tokenize=False,
            add_generation_prompt=False,
        )
        return {"text": texts}

    train_dataset = train_dataset.map(tokenize_fn, remove_columns=["messages", "instruction", "input", "output", "entities", "intent", "intent_confidence"])
    eval_dataset = eval_dataset.map(tokenize_fn, remove_columns=["messages", "instruction", "input", "output", "entities", "intent", "intent_confidence"])

    return train_dataset, eval_dataset


def main():
    base = Path(__file__).resolve().parent.parent
    config_path = base / "training" / "config.yaml"

    config = load_config(str(config_path))
    tconfig = config.get("training", {})
    oconfig = config.get("output", {})

    set_seed(tconfig.get("seed", 42))

    mlconf = config.get("mlflow", {})
    setup_mlflow(
        experiment_name=mlconf.get("experiment_name", "qwen2.5-7b-instruct-finetune"),
        tracking_uri=mlconf.get("tracking_uri"),
    )

    print("Loading model and tokenizer...")
    model, tokenizer = load_model_and_tokenizer(config)

    print("Loading datasets...")
    train_dataset, eval_dataset = load_datasets(config, tokenizer)
    print(f"Train: {len(train_dataset)} samples, Eval: {len(eval_dataset)} samples")

    training_args = TrainingArguments(
        output_dir=str(base / oconfig.get("output_dir", "checkpoints/qwen2.5-7b-instruct-lora")),
        learning_rate=tconfig.get("learning_rate", 2e-4),
        num_train_epochs=tconfig.get("num_train_epochs", 3),
        per_device_train_batch_size=tconfig.get("per_device_train_batch_size", 4),
        per_device_eval_batch_size=tconfig.get("per_device_eval_batch_size", 4),
        gradient_accumulation_steps=tconfig.get("gradient_accumulation_steps", 4),
        gradient_checkpointing=tconfig.get("gradient_checkpointing", True),
        max_grad_norm=tconfig.get("max_grad_norm", 0.3),
        warmup_ratio=tconfig.get("warmup_ratio", 0.03),
        lr_scheduler_type=tconfig.get("lr_scheduler_type", "cosine"),
        logging_steps=tconfig.get("logging_steps", 10),
        save_steps=tconfig.get("save_steps", 200),
        save_total_limit=tconfig.get("save_total_limit", 3),
        eval_steps=tconfig.get("eval_steps", 200),
        evaluation_strategy=tconfig.get("evaluation_strategy", "steps"),
        load_best_model_at_end=tconfig.get("load_best_model_at_end", True),
        metric_for_best_model=tconfig.get("metric_for_best_model", "eval_loss"),
        greater_is_better=tconfig.get("greater_is_better", False),
        remove_unused_columns=tconfig.get("remove_unused_columns", False),
        dataloader_num_workers=tconfig.get("dataloader_num_workers", 4),
        fp16=tconfig.get("fp16", False),
        bf16=tconfig.get("bf16", True),
        optim=tconfig.get("optim", "paged_adamw_8bit"),
        report_to=tconfig.get("report_to", "mlflow"),
        seed=tconfig.get("seed", 42),
        ddp_find_unused_parameters=False if torch.cuda.device_count() > 1 else None,
        save_strategy="steps",
        logging_dir=str(base / "logs"),
        run_name=oconfig.get("adapter_name", "enterprise-agent-hub"),
    )

    max_seq_length = tconfig.get("max_seq_length", 2048)

    trainer = SFTTrainer(
        model=model,
        tokenizer=tokenizer,
        args=training_args,
        train_dataset=train_dataset,
        eval_dataset=eval_dataset,
        max_seq_length=max_seq_length,
        dataset_text_field="text",
        packing=tconfig.get("packing", False),
    )

    with mlflow.start_run(run_name=oconfig.get("adapter_name", "enterprise-agent-hub")):
        mlflow.log_params({
            "model_name": config.get("model", {}).get("name"),
            "lora_rank": config.get("lora", {}).get("rank"),
            "lora_alpha": config.get("lora", {}).get("alpha"),
            "learning_rate": tconfig.get("learning_rate"),
            "num_epochs": tconfig.get("num_train_epochs"),
            "batch_size": tconfig.get("per_device_train_batch_size"),
            "gradient_accumulation_steps": tconfig.get("gradient_accumulation_steps"),
            "max_seq_length": max_seq_length,
            "train_samples": len(train_dataset),
            "eval_samples": len(eval_dataset),
            "quantization": config.get("quantization", {}).get("bnb_4bit_quant_type"),
            "optimizer": tconfig.get("optim"),
        })

        print("Starting training...")
        trainer.train()

        print("Saving final model...")
        final_output_dir = str(base / oconfig.get("output_dir", "checkpoints/qwen2.5-7b-instruct-lora") / "final")
        trainer.save_model(final_output_dir)
        tokenizer.save_pretrained(final_output_dir)

        print("Running evaluation...")
        eval_results = trainer.evaluate()
        print(f"Evaluation results: {eval_results}")

        mlflow.log_metrics({
            "eval_loss": eval_results.get("eval_loss", 0),
            "eval_runtime": eval_results.get("eval_runtime", 0),
        })

        perplexity = math.exp(eval_results.get("eval_loss", 0))
        mlflow.log_metric("perplexity", perplexity)
        print(f"Perplexity: {perplexity}")

        log_model_to_registry(
            model=model,
            artifact_path="model",
            model_name=mlconf.get("registry_model_name", "enterprise-agent-hub-qwen"),
            stage=mlconf.get("registry_stage", "Staging"),
            registered_model_version=None,
        )

        mlflow.log_artifacts(final_output_dir, artifact_path="lora_adapter")

    print("Training complete!")


if __name__ == "__main__":
    main()
