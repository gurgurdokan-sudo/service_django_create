import { useEffect, useState } from 'react';
import { ImageOff } from 'lucide-react';

export function ImageWithFallback({
  src,
  alt,
  className = '',
  fallbackTitle = '民の家 施設写真',
}) {
  const [hasError, setHasError] = useState(false);

  useEffect(() => {
    setHasError(false);
  }, [src]);

  if (hasError || !src) {
    return (
      <div
        role="img"
        aria-label={alt}
        className={`flex flex-col items-center justify-center bg-gradient-to-br from-amber-50 via-stone-100 to-emerald-50 text-stone-600 p-6 text-center ${className}`}
      >
        <div className="w-12 h-12 rounded-2xl bg-white border border-stone-200 flex items-center justify-center mb-3 shadow-xs">
          <ImageOff className="w-5 h-5 text-amber-600" aria-hidden="true" />
        </div>
        <p className="font-display font-bold text-sm text-stone-800">{fallbackTitle}</p>
        <p className="text-xs text-stone-500 mt-1 max-w-xs">{alt}</p>
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={alt}
      referrerPolicy="no-referrer"
      onError={() => setHasError(true)}
      className={className}
    />
  );
}