import { Button } from '../components/Button.tsx'
import { EmptyState } from '../components/EmptyState.tsx'
import { Field } from '../components/Field.tsx'
import { PageHeader } from '../components/PageHeader.tsx'

export function AssistantView() {
  return (
    <div className="stack stack-fill">
      <PageHeader
        title="Assistant"
        description="No model is connected. Debugging, refactoring, and test generation are not implemented."
      />
      <section className="assistant" aria-label="Assistant thread">
        <div className="assistant-thread">
          <EmptyState
            title="No messages"
            description="Replies will show here after a model is connected. This build does not send prompts."
          />
        </div>
        <div className="composer">
          <Field
            id="assistant-message"
            label="Message"
            placeholder="Not available in this build"
            multiline
          />
          <Button disabled>Send</Button>
        </div>
      </section>
    </div>
  )
}
