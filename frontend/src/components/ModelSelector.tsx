import type { AIProvider, ModelAvailability } from '../types.ts'
import type { ProviderStatus as ProviderStatusDto } from '../services/repositoryApi.ts'

export function ModelSelector({
  status,
  value,
  onChange,
  disabled,
}: {
  status: ProviderStatusDto | null
  value: AIProvider
  onChange: (provider: AIProvider) => void
  disabled?: boolean
}) {
  const ollamaAvailable = Boolean(status?.llm_available)
  const openaiConfigured = Boolean(status?.openai_configured)
  const openaiAvailable = openaiConfigured && Boolean(status?.llm_available)

  const options: ModelAvailability[] = [
    {
      provider: 'ollama',
      label: status?.llm_model || 'Ollama',
      available: ollamaAvailable,
      configured: true,
      local: true,
    },
    {
      provider: 'openai',
      label: status?.openai_model || 'OpenAI',
      available: openaiAvailable,
      configured: openaiConfigured,
      local: false,
    },
  ]

  const selectable = options.filter((o) => o.available && o.configured)

  function handleChange(event: React.ChangeEvent<HTMLSelectElement>) {
    const provider = event.target.value as AIProvider
    if (selectable.some((o) => o.provider === provider)) {
      onChange(provider)
    }
  }

  const current = options.find((o) => o.provider === value)

  return (
    <div className="field">
      <span>Model provider</span>
      <select
        className="input"
        value={value}
        onChange={handleChange}
        disabled={disabled || selectable.length === 0}
      >
        {options.map((option) => {
          const usable = option.available && option.configured
          return (
            <option
              key={option.provider}
              value={option.provider}
              disabled={!usable}
            >
              {usable ? '●' : '○'}
              {' '}
              {option.label}
              {' · '}
              {option.local ? 'local' : 'cloud'}
              {usable ? ' · available' : ' · unavailable'}
            </option>
          )
        })}
      </select>
      <p className="mono" style={{ fontSize: '11px', marginTop: 4 }}>
        {current ? `${current.local ? 'Local' : 'Cloud'} provider: ${current.label}` : ''}
        {selectable.length === 0 && ' No AI provider is currently available.'}
      </p>
    </div>
  )
}
