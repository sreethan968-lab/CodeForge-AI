import { Component, type ReactNode } from 'react'

type GraphErrorBoundaryProps = {
  children: ReactNode
}

type GraphErrorBoundaryState = {
  error: Error | null
}

export class GraphErrorBoundary extends Component<
  GraphErrorBoundaryProps,
  GraphErrorBoundaryState
> {
  state: GraphErrorBoundaryState = { error: null }

  static getDerivedStateFromError(error: Error): GraphErrorBoundaryState {
    return { error }
  }

  render() {
    if (this.state.error) {
      return (
        <div className="surface">
          <div className="viewer-empty">
            <h3>Graph renderer unavailable</h3>
            <p>{this.state.error.message}</p>
            <button type="button" className="button" onClick={() => window.location.reload()}>
              Reload application
            </button>
          </div>
        </div>
      )
    }
    return this.props.children
  }
}