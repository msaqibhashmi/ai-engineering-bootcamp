import { cn } from "@/lib/utils";

/** The Sagewing mark: three sage-leaf feathers fanning into a wing. Original artwork. */
export function Logo({ className, id = "sw" }: { className?: string; id?: string }) {
  return (
    <svg
      viewBox="0 0 64 64"
      fill="none"
      role="img"
      aria-label="Sagewing logo"
      className={cn("size-8", className)}
    >
      <defs>
        <linearGradient id={`${id}-g`} x1="8" y1="4" x2="56" y2="60" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#86B08F" />
          <stop offset="1" stopColor="#3A6B4C" />
        </linearGradient>
        <path id={`${id}-f`} d="M0 0C3-12 15-22 32-23C31-8 17 3 0 0Z" />
      </defs>
      <rect width="64" height="64" rx="16" fill={`url(#${id}-g)`} />
      <g transform="translate(15 47)" fill="#fff">
        <use href={`#${id}-f`} transform="rotate(26) scale(.84)" opacity=".45" />
        <use href={`#${id}-f`} transform="rotate(8) scale(.92)" opacity=".72" />
        <use href={`#${id}-f`} transform="rotate(-12)" />
      </g>
    </svg>
  );
}
