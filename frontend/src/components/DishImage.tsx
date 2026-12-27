import React, { useEffect, useState } from 'react';
import { UtensilsCrossed } from 'lucide-react';

interface DishImageProps {
  src?: string | null;
  alt: string;
  vegType?: 'veg' | 'egg' | 'nonveg';
  className?: string;
  imgClassName?: string;
  loading?: 'lazy' | 'eager';
  compact?: boolean;
}

const FALLBACK_STYLES: Record<'veg' | 'egg' | 'nonveg', string> = {
  veg: 'from-emerald-50 to-cream-dark text-forest dark:from-emerald-950/60 dark:to-[#101915] dark:text-emerald-300',
  egg: 'from-amber-50 to-cream-dark text-amber-800 dark:from-amber-950/50 dark:to-[#101915] dark:text-amber-300',
  nonveg: 'from-orange-50 to-cream-dark text-orange-900 dark:from-orange-950/40 dark:to-[#101915] dark:text-orange-200',
};

function getInitials(name: string): string {
  const cleaned = name.replace(/\(.*?\)/g, '').trim();
  const words = cleaned.split(/\s+/).filter(Boolean);
  if (words.length === 0) return 'DG';
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase();
  return (words[0][0] + words[1][0]).toUpperCase();
}

/**
 * Renders an individual dish photograph with graceful loading skeleton and
 * a dish-specific neutral fallback (never repeating a generic food photo).
 */
export const DishImage: React.FC<DishImageProps> = ({
  src,
  alt,
  vegType = 'veg',
  className = '',
  imgClassName = '',
  loading = 'lazy',
  compact = false,
}) => {
  const [failed, setFailed] = useState(!src);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    setFailed(!src);
    setLoaded(false);
  }, [src]);

  if (failed || !src) {
    const tone = FALLBACK_STYLES[vegType] || FALLBACK_STYLES.veg;
    return (
      <div
        className={`relative flex flex-col items-center justify-center bg-gradient-to-br ${tone} select-none ${className}`}
        role="img"
        aria-label={alt}
      >
        <UtensilsCrossed className={compact ? 'w-4 h-4 opacity-50' : 'w-6 h-6 opacity-50 mb-1'} />
        {!compact && (
          <>
            <span className="text-xs font-extrabold tracking-wide opacity-80">{getInitials(alt)}</span>
            <span className="text-[10px] font-medium opacity-60 px-2 text-center line-clamp-1 max-w-full">
              {alt}
            </span>
          </>
        )}
      </div>
    );
  }

  return (
    <div className={`relative overflow-hidden bg-cream-dark dark:bg-[#0F1713] ${className}`}>
      {!loaded && (
        <div
          className="absolute inset-0 animate-pulse bg-gradient-to-r from-cream-dark via-cream to-cream-dark dark:from-[#16201B] dark:via-[#1E2C25] dark:to-[#16201B]"
          aria-hidden="true"
        />
      )}
      <img
        src={src}
        alt={alt}
        loading={loading}
        decoding="async"
        onLoad={() => setLoaded(true)}
        onError={() => setFailed(true)}
        className={`w-full h-full object-cover object-center transition-opacity duration-300 ${
          loaded ? 'opacity-100' : 'opacity-0'
        } ${imgClassName}`}
      />
    </div>
  );
};
