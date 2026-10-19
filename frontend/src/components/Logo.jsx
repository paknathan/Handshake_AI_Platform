/**
 * The app's logo: an "H" monogram whose crossbar is a wavy clasp, with an
 * amber dot where the two sides meet. This is an original mark made for this
 * project, not the logo of any real company.
 *
 * `light` renders the wordmark in white, for use on the brand-colored panel.
 */
export function LogoMark({ size = 36 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" role="img" aria-label="Handshake logo" style={{ flex: `0 0 ${size}px` }}>
      <rect width="40" height="40" rx="10" fill="var(--hs-brand)" />
      <path d="M12 10v20M28 10v20" stroke="#fff" strokeWidth="4.5" strokeLinecap="round" />
      <path d="M12 21c5-5 11 5 16 0" stroke="#fff" strokeWidth="4.5" strokeLinecap="round" fill="none" />
      <circle cx="20" cy="20.5" r="2.6" fill="var(--hs-accent)" />
    </svg>
  )
}

export default function Logo({ size = 36, light = false, withText = true }) {
  return (
    <span className={`hs-brand${light ? ' light' : ''}`}>
      {light ? (
        // On the brand-colored panel the tile itself is white with a brand-colored H.
        <svg width={size} height={size} viewBox="0 0 40 40" role="img" aria-label="Handshake logo" style={{ flex: `0 0 ${size}px` }}>
          <rect width="40" height="40" rx="10" fill="#fff" />
          <path d="M12 10v20M28 10v20" stroke="var(--hs-brand)" strokeWidth="4.5" strokeLinecap="round" />
          <path d="M12 21c5-5 11 5 16 0" stroke="var(--hs-brand)" strokeWidth="4.5" strokeLinecap="round" fill="none" />
          <circle cx="20" cy="20.5" r="2.6" fill="var(--hs-accent)" />
        </svg>
      ) : (
        <LogoMark size={size} />
      )}
      {withText && <span>Handshake</span>}
    </span>
  )
}
