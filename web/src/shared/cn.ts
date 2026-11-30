import { clsx, type ClassValue } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

// The theme's own font sizes (index.css @theme), so tailwind-merge does not read text-label as
// a colour and drop it next to text-ink.
const twMerge = extendTailwindMerge({
  extend: {
    theme: { text: ["label", "small", "body", "card", "h3", "pres", "pres-small", "pres-big"] },
  },
});

/** Class names joined with clsx, Tailwind conflicts resolved by tailwind-merge. */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}
