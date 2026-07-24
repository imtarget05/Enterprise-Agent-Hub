import type { Config } from 'tailwindcss'

const config: Config = {
  content: ['./app/**/*.{ts,tsx}', './components/**/*.{ts,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        surface: {
          50: '#f8fafc',
          100: '#f1f5f9',
          200: '#e2e8f0',
          700: '#1e293b',
          800: '#1a1f2e',
          850: '#151923',
          900: '#0f1219',
          950: '#0a0d14',
        },
        accent: {
          DEFAULT: '#22c55e',
          hover: '#16a34a',
          muted: '#166534',
        },
        agent: {
          idle: '#6b7280',
          running: '#22c55e',
          error: '#ef4444',
        },
      },
    },
  },
  plugins: [],
}
export default config
