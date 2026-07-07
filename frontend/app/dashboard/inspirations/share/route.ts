import { NextRequest, NextResponse } from 'next/server';
import { getToken } from 'next-auth/jwt';
import { detectSourcePlatform, extractUrl } from '@/lib/inspirations';

const BACKEND_URL =
  process.env.BACKEND_URL ||
  process.env.NEXT_PUBLIC_API_URL ||
  'http://backend:8000';

function redirectTo(request: NextRequest, path: string) {
  // 303 so the browser follows the share POST with a GET
  return NextResponse.redirect(new URL(path, request.url), 303);
}

/**
 * PWA share_target endpoint (see public/manifest.json).
 *
 * Receives the OS share sheet POST (image file + optional url/text/title),
 * forwards it to the backend as a new inspiration, and lands on the
 * inspirations page. Files cannot survive a redirect, so this must run
 * server-side rather than in the client add-inspiration flow.
 */
export async function POST(request: NextRequest) {
  let formData: FormData;
  try {
    formData = await request.formData();
  } catch {
    return redirectTo(request, '/dashboard/inspirations?share=error');
  }

  const image = formData.get('image');
  const sharedUrl =
    extractUrl(formData.get('url')?.toString()) ||
    extractUrl(formData.get('text')?.toString()) ||
    extractUrl(formData.get('title')?.toString());

  // URL-only share (no image): land on the add flow with the link prefilled
  if (!(image instanceof File) || image.size === 0) {
    const params = new URLSearchParams({ add: '1' });
    if (sharedUrl) params.set('url', sharedUrl);
    return redirectTo(request, `/dashboard/inspirations?${params.toString()}`);
  }

  const token = await getToken({ req: request });
  const accessToken = token?.accessToken;
  if (!accessToken) {
    return redirectTo(request, '/dashboard/inspirations?share=unauthenticated');
  }

  const backendForm = new FormData();
  backendForm.append('image', image);
  if (sharedUrl) {
    backendForm.append('source_url', sharedUrl);
    const platform = detectSourcePlatform(sharedUrl);
    if (platform) backendForm.append('source_platform', platform);
  }

  try {
    const response = await fetch(`${BACKEND_URL}/api/v1/inspirations`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${accessToken}` },
      body: backendForm,
    });

    if (!response.ok) {
      return redirectTo(request, '/dashboard/inspirations?share=error');
    }

    const inspiration = (await response.json().catch(() => null)) as { id?: string } | null;
    return redirectTo(
      request,
      inspiration?.id
        ? `/dashboard/inspirations/${inspiration.id}`
        : '/dashboard/inspirations'
    );
  } catch {
    return redirectTo(request, '/dashboard/inspirations?share=error');
  }
}

// Graceful fallback if the share endpoint is opened directly
export async function GET(request: NextRequest) {
  return redirectTo(request, '/dashboard/inspirations?add=1');
}
