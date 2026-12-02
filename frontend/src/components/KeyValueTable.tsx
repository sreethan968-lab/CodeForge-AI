export type KeyValueRow = {
  label: string
  value: string
  mono?: boolean
}

type KeyValueTableProps = {
  rows: KeyValueRow[]
  label: string
}

export function KeyValueTable({ rows, label }: KeyValueTableProps) {
  return (
    <table className="data">
      <caption className="sr-only">{label}</caption>
      <tbody>
        {rows.map((row) => (
          <tr key={row.label}>
            <th scope="row">{row.label}</th>
            <td className={row.mono ? 'mono' : undefined}>{row.value}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
