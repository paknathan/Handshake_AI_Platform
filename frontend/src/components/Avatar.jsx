import assetUrl from '../utils/assetUrl.js'

/** Profile picture, or a grey circle with initials when there isn't one. */
export default function Avatar({ src, name = '', size = 48 }) {
  const url = assetUrl(src)
  if (url) {
    return (
      <img
        src={url}
        alt={name ? `${name}'s profile picture` : 'Profile picture'}
        width={size}
        height={size}
        className="rounded-circle"
        style={{ objectFit: 'cover' }}
      />
    )
  }
  const initials = name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join('')
  return (
    <div
      className="rounded-circle bg-secondary text-white d-inline-flex align-items-center justify-content-center"
      style={{ width: size, height: size, fontSize: size * 0.4 }}
      aria-label="No profile picture"
    >
      {initials || '?'}
    </div>
  )
}
