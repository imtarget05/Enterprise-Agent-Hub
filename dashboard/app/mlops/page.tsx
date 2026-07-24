'use client'

import { RouteGuard } from '@/components/RouteGuard'
import { FlaskConical } from 'lucide-react'

export default function MlopsPage() {
  return (
    <RouteGuard>
      <div className="flex flex-col items-center justify-center py-24 text-center">
        <div className="w-16 h-16 rounded-2xl bg-surface-800 border border-surface-700 flex items-center justify-center mb-6">
          <FlaskConical size={28} className="text-gray-500" />
        </div>
        <h2 className="text-lg font-semibold text-white mb-2">MLOps Pipeline</h2>
        <p className="text-sm text-gray-500 max-w-md mb-6">
          Fine-tune Qwen2.5-7B-Instruct with LoRA/QLoRA, track experiments with MLflow,
          serve with vLLM, and monitor drift — all from this dashboard.
        </p>
        <div className="card px-6 py-3 border-accent/30 bg-accent/5">
          <p className="text-sm text-accent font-medium">Coming soon — Phase 2</p>
        </div>
        <p className="text-xs text-gray-600 mt-4">
          Dataset upload, trigger training, model version management, promote/rollback.
        </p>
      </div>
    </RouteGuard>
  )
}
