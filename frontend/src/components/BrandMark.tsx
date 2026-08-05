type BrandMarkProps = {
  className?: string;
};

/**
 * The Proof Aperture: a bounded evidence frame, a cited decision node and the
 * causal stem that resolves at the root-cause node.
 */
export function BrandMark({ className }: BrandMarkProps) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      viewBox="0 0 32 32"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
    >
      <path
        className="brand-mark__frame"
        d="M11 4H5.5A1.5 1.5 0 0 0 4 5.5V11M21 4h5.5A1.5 1.5 0 0 1 28 5.5V11M11 28H5.5A1.5 1.5 0 0 1 4 26.5V21M21 28h5.5a1.5 1.5 0 0 0 1.5-1.5V21"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="square"
      />
      <circle cx="16" cy="13" r="3.25" stroke="currentColor" strokeWidth="2" />
      <circle className="brand-mark__signal" cx="16" cy="13" r="1.35" />
      <path d="M16 16.25V22" stroke="currentColor" strokeWidth="2" />
      <circle cx="16" cy="24.5" r="2.5" stroke="currentColor" strokeWidth="2" />
    </svg>
  );
}
