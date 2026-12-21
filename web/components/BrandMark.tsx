export function BrandMark({ size = 22 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path d="M5 19v-5M12 19V9M19 19V4" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" />
      <circle cx="19" cy="4" r="2" fill="currentColor" />
    </svg>
  );
}
