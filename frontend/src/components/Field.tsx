type FieldProps = {
  id: string
  label: string
  placeholder: string
  multiline?: boolean
}

export function Field({ id, label, placeholder, multiline = false }: FieldProps) {
  return (
    <label className="field" htmlFor={id}>
      <span>{label}</span>
      {multiline ? (
        <textarea
          id={id}
          className="textarea"
          rows={3}
          placeholder={placeholder}
          disabled
          readOnly
        />
      ) : (
        <input
          id={id}
          className="input"
          type="text"
          value=""
          placeholder={placeholder}
          disabled
          readOnly
        />
      )}
    </label>
  )
}
