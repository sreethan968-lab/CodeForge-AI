import { useEffect, useState } from 'react'
import { apiFetch } from '../services/apiClient.ts'

import type { BackendStatus, ConnectionState } from '../types.ts'

type HealthResponse = {
  status: string
}

type RootResponse = {
  name: string
  version: string
  status: string
}

const initialStatus: BackendStatus = {
  connection: 'loading',
  serviceName: 'CODEFORGE AI',
  serviceVersion: '0.1.0',
}

export function useBackendStatus(): BackendStatus {
  const [connection, setConnection] = useState<ConnectionState>(initialStatus.connection)
  const [serviceName, setServiceName] = useState(initialStatus.serviceName)
  const [serviceVersion, setServiceVersion] = useState(initialStatus.serviceVersion)

  useEffect(() => {
    let cancelled = false

    async function loadStatus() {
      try {
        const healthResponse = await apiFetch('/api/health')
        if (!healthResponse.ok) {
          throw new Error(`Health check failed with ${healthResponse.status}`)
        }
        const health = (await healthResponse.json()) as HealthResponse
        if (health.status !== 'ok') {
          throw new Error('Health payload was not ok')
        }

        const rootResponse = await apiFetch('/api/')
        if (!rootResponse.ok) {
          throw new Error(`Root check failed with ${rootResponse.status}`)
        }
        const root = (await rootResponse.json()) as RootResponse
        if (cancelled) {
          return
        }
        setServiceName(root.name)
        setServiceVersion(root.version)
        setConnection('connected')
      } catch {
        if (!cancelled) {
          setConnection('unreachable')
        }
      }
    }

    void loadStatus()
    return () => {
      cancelled = true
    }
  }, [])

  return { connection, serviceName, serviceVersion }
}
