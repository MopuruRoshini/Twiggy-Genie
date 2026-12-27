import React from 'react';

interface TwiggyGenieIconProps {
  className?: string;
  /**
   * 'light' (default): deep forest-green badge with white wing & warm-orange spark (for light surfaces).
   * 'dark': warm-cream badge with forest-green wing & warm-orange spark (for dark surfaces).
   * 'auto': switches automatically with Tailwind dark mode.
   */
  variant?: 'light' | 'dark' | 'auto';
}

interface BrandLogoProps {
  compact?: boolean;
  /** Set true when rendered over a dark background (e.g. footer). */
  light?: boolean;
}

const WING_PATH =
  'M9.2 28.4C11.1 21.4 16.6 16.3 24.6 15.1C22.6 18.2 20.8 20.6 19.0 22.3C22.4 21.2 25.6 21.0 28.6 21.8C24.5 25.8 18.6 28.6 12.7 29.1C11.1 29.2 9.9 28.9 9.2 28.4Z';

const SPARK_PATH =
  'M27.8 7.6L28.82 10.68L31.9 11.7L28.82 12.72L27.8 15.8L26.78 12.72L23.7 11.7L26.78 10.68L27.8 7.6Z';

/**
 * Twiggy Genie signature brand symbol:
 * Minimalist soaring abstract wing (delivery + genie rise) paired with a
 * warm-orange 4-point spark (AI intelligence). Flat, crisp, scalable SVG.
 */
export const TwiggyGenieIcon: React.FC<TwiggyGenieIconProps> = ({
  className = 'w-9 h-9',
  variant = 'auto',
}) => {
  if (variant === 'dark') {
    return (
      <svg viewBox="0 0 40 40" fill="none" className={className} aria-hidden="true">
        <rect x="2" y="2" width="36" height="36" rx="10" fill="#FFF9F0" />
        <path d={WING_PATH} fill="#064B3D" />
        <path d={SPARK_PATH} fill="#FF922E" />
      </svg>
    );
  }

  if (variant === 'light') {
    return (
      <svg viewBox="0 0 40 40" fill="none" className={className} aria-hidden="true">
        <rect x="2" y="2" width="36" height="36" rx="10" fill="#064B3D" />
        <path d={WING_PATH} fill="#FFFFFF" />
        <path d={SPARK_PATH} fill="#FF922E" />
      </svg>
    );
  }

  return (
    <svg viewBox="0 0 40 40" fill="none" className={className} aria-hidden="true">
      <rect
        x="2"
        y="2"
        width="36"
        height="36"
        rx="10"
        className="fill-[#064B3D] dark:fill-[#FFF9F0] transition-colors"
      />
      <path d={WING_PATH} className="fill-white dark:fill-[#064B3D] transition-colors" />
      <path d={SPARK_PATH} fill="#FF922E" />
    </svg>
  );
};

export const BrandLogo: React.FC<BrandLogoProps> = ({ compact = false, light = false }) => (
  <span className="inline-flex items-center gap-2.5 select-none">
    <TwiggyGenieIcon
      variant={light ? 'dark' : 'auto'}
      className={compact ? 'w-7 h-7 shrink-0' : 'w-9 h-9 shrink-0'}
    />
    <span
      className={`font-display font-extrabold tracking-[-0.025em] flex items-center leading-none ${
        compact ? 'text-[17px]' : 'text-[21px]'
      }`}
    >
      <span className={light ? 'text-white' : 'text-charcoal dark:text-white'}>Twiggy</span>
      <span className={light ? 'text-brand-orange ml-1' : 'text-forest dark:text-brand-orange ml-1'}>
        Genie
      </span>
    </span>
  </span>
);
