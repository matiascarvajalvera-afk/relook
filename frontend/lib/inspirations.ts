// Shared inspiration helpers usable from both client components and route handlers.

import { SourcePlatform } from '@/lib/types';

const PLATFORM_HOSTS: Array<{ platform: SourcePlatform; patterns: RegExp[] }> = [
  { platform: 'instagram', patterns: [/(^|\.)instagram\.com$/, /(^|\.)instagr\.am$/] },
  { platform: 'tiktok', patterns: [/(^|\.)tiktok\.com$/] },
  { platform: 'pinterest', patterns: [/(^|\.)pinterest\.[a-z.]+$/, /(^|\.)pin\.it$/] },
];

/** Detect the source platform from a shared/pasted URL hostname. */
export function detectSourcePlatform(url: string): SourcePlatform | undefined {
  if (!url) return undefined;
  let hostname: string;
  try {
    hostname = new URL(url.startsWith('http') ? url : `https://${url}`).hostname.toLowerCase();
  } catch {
    return undefined;
  }
  for (const { platform, patterns } of PLATFORM_HOSTS) {
    if (patterns.some((p) => p.test(hostname))) return platform;
  }
  return 'other';
}

/** Extract the first URL from a block of shared text (share_target `text` field). */
export function extractUrl(text: string | null | undefined): string | undefined {
  if (!text) return undefined;
  const match = text.match(/https?:\/\/\S+/);
  return match ? match[0] : undefined;
}

export const PLATFORM_LABELS: Record<SourcePlatform, string> = {
  instagram: 'Instagram',
  tiktok: 'TikTok',
  pinterest: 'Pinterest',
  other: 'Web',
};

/** Match score thresholds shared by badges and gap logic (mirrors backend 0.4 gap threshold). */
export const SCORE_GOOD = 0.7;
export const SCORE_OK = 0.4;

export function scoreBadgeClass(score: number): string {
  if (score >= SCORE_GOOD) return 'bg-emerald-600 text-white';
  if (score >= SCORE_OK) return 'bg-amber-500 text-white';
  return 'bg-muted text-muted-foreground';
}
