import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import App from './App.tsx'
import { clearAuthRequired } from './services/apiClient.ts'

vi.mock('./hooks/useBackendStatus.ts', () => ({
  useBackendStatus: () => ({
    connection: 'connected',
    serviceName: 'CodeForge AI',
    serviceVersion: '0.1.0',
  }),
}))

function jsonResponse(body: unknown, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response
}

describe('App auth-required handling and mobile navigation focus', () => {
  beforeEach(() => {
    clearAuthRequired()
    window.localStorage.clear()
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('shows an auth-required notice with Settings navigation when the API returns 401', async () => {
    const user = userEvent.setup()
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse({ detail: 'Invalid or missing API credentials.' }, 401),
      ),
    )

    render(<App />)

    const notice = await screen.findByText(
      /Authentication required\. Add the service owner API token in Settings/,
    )
    expect(notice).toBeInTheDocument()

    const openSettings = screen.getByRole('button', { name: 'Open Settings' })
    await user.click(openSettings)

    expect(
      await screen.findByRole('heading', { level: 1, name: 'Settings' }),
    ).toBeInTheDocument()
    expect(
      await screen.findByText(
        /Authentication required\. Enter the service owner API token below/,
      ),
    ).toBeInTheDocument()
    expect(screen.getByLabelText('Service owner API token')).toBeInTheDocument()
  })

  it('clears the auth-required state after creating an API session', async () => {
    const user = userEvent.setup()
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      if (url.endsWith('/api/auth/session') && init?.method === 'POST') {
        return jsonResponse({ authenticated: true }, 200)
      }
      if (url.endsWith('/api/providers/status')) {
        return jsonResponse(
          {
            llm_provider: 'ollama',
            llm_model: 'test',
            llm_available: true,
            embedding_provider: 'ollama',
            embedding_model: 'test',
            embedding_available: true,
            qdrant_url: 'http://127.0.0.1:6333',
            qdrant_configured: true,
            llm_num_ctx: 4096,
            llm_num_predict: 512,
            llm_max_context_chars: 8000,
            llm_temperature: 0,
            openai_enabled: false,
            openai_model: 'test',
            openai_configured: false,
          },
          200,
        )
      }
      return jsonResponse({ detail: 'Invalid or missing API credentials.' }, 401)
    })
    vi.stubGlobal('fetch', fetchMock)

    render(<App />)
    await user.click(await screen.findByRole('button', { name: 'Open Settings' }))
    const tokenInput = await screen.findByLabelText('Service owner API token')
    await user.type(tokenInput, 'test-token')
    await user.click(screen.getByRole('button', { name: 'Create secure session' }))

    expect(
      await screen.findByText(/Authenticated with an HTTP-only session cookie/),
    ).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(
      screen.queryByText(
        /Authentication required\. Enter the service owner API token below/,
      ),
    ).not.toBeInTheDocument()
  })

  it('returns focus to the menu button when the mobile sidebar closes with Escape', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse({
          repositories: 0,
          indexed_files: 0,
          readable_files: 0,
          analyzed_files: 0,
          symbols: 0,
          search_documents: 0,
          workflow_runs: 0,
        }),
      ),
    )

    render(<App />)
    const menuButton = screen.getByRole('button', { name: 'Menu' })
    expect(menuButton).toHaveAttribute('aria-expanded', 'false')

    fireEvent.click(menuButton)
    const sidebar = document.getElementById('sidebar')
    expect(sidebar).toHaveClass('is-open')
    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Close' })).toHaveFocus()
    })

    fireEvent.keyDown(window, { key: 'Escape' })

    await waitFor(() => {
      expect(menuButton).toHaveAttribute('aria-expanded', 'false')
      expect(menuButton).toHaveFocus()
    })
    expect(sidebar).not.toHaveClass('is-open')
  })

  it('returns focus to the menu button after selecting a destination from the open sidebar', async () => {
    const user = userEvent.setup()
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse([])),
    )

    render(<App />)
    const menuButton = screen.getByRole('button', { name: 'Menu' })
    await user.click(menuButton)
    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Close' })).toHaveFocus()
    })

    await user.click(screen.getAllByRole('button', { name: 'Activity' })[0])

    expect(menuButton).toHaveAttribute('aria-expanded', 'false')
    await waitFor(() => {
      expect(menuButton).toHaveFocus()
    })
  })
})
