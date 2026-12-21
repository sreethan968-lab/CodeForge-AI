import { useSyncExternalStore } from 'react'

import { isAuthRequired, subscribeAuthRequired } from '../services/apiClient.ts'

export function useAuthRequired(): boolean {
  return useSyncExternalStore(subscribeAuthRequired, isAuthRequired)
}
