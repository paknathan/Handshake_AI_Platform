/**
 * Square tile with a company's first letter, in a color picked from its name,
 * so every company looks distinct without needing a logo image.
 */
const COLORS = ['#2f45d6', '#0e8f6f', '#c2410c', '#7c3aed', '#be185d', '#0369a1', '#4d7c0f', '#b45309']

export default function CompanyTile({ name = '', size = 48 }) {
  let hash = 0
  for (const ch of name) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0
  const letter = (name.trim()[0] || '?').toUpperCase()
  return (
    <span
      className="hs-logo-tile"
      style={{ width: size, height: size, flexBasis: size, background: COLORS[hash % COLORS.length], fontSize: size * 0.42 }}
      aria-hidden="true"
    >
      {letter}
    </span>
  )
}
