'use client';

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useSession } from 'next-auth/react';
import { api, getAccessToken, setAccessToken, ApiError, NetworkError } from '@/lib/api';
import {
  Inspiration,
  InspirationListResponse,
  GarmentMatchGroup,
} from '@/lib/types';

// Helper to set token if available (for NextAuth mode) — mirrors use-items.ts
function useSetTokenIfAvailable() {
  const { data: session } = useSession();
  if (session?.accessToken) {
    setAccessToken(session.accessToken as string);
  }
}

function isAnalyzing(status: Inspiration['status'] | undefined): boolean {
  return status === 'pending' || status === 'processing';
}

export function useInspirations(page = 1, pageSize = 20) {
  const { status } = useSession();
  useSetTokenIfAvailable();

  return useQuery({
    queryKey: ['inspirations', page, pageSize],
    queryFn: () =>
      api.get<InspirationListResponse>('/inspirations', {
        params: { page: String(page), page_size: String(pageSize) },
      }),
    enabled: status !== 'loading',
    // Poll faster while any inspiration is still being analyzed
    refetchInterval: (query) => {
      const data = query.state.data as InspirationListResponse | undefined;
      const hasAnalyzing = data?.inspirations?.some((i) => isAnalyzing(i.status));
      return hasAnalyzing ? 5000 : 30000;
    },
  });
}

export function useInspiration(inspirationId: string) {
  const { status } = useSession();
  useSetTokenIfAvailable();

  return useQuery({
    queryKey: ['inspiration', inspirationId],
    queryFn: () => api.get<Inspiration>(`/inspirations/${inspirationId}`),
    enabled: !!inspirationId && status !== 'loading',
    refetchInterval: (query) => {
      const data = query.state.data as Inspiration | undefined;
      return isAnalyzing(data?.status) ? 3000 : false;
    },
  });
}

// Backend may return the per-garment groups as a bare array or wrapped in { garments: [...] }
type MatchesResponse = GarmentMatchGroup[] | { garments: GarmentMatchGroup[] };

export function useInspirationMatches(inspirationId: string, enabled = true) {
  const { status } = useSession();
  useSetTokenIfAvailable();

  return useQuery({
    queryKey: ['inspiration-matches', inspirationId],
    queryFn: () => api.get<MatchesResponse>(`/inspirations/${inspirationId}/matches`),
    select: (data): GarmentMatchGroup[] => (Array.isArray(data) ? data : data.garments ?? []),
    enabled: !!inspirationId && enabled && status !== 'loading',
  });
}

export interface CreateInspirationInput {
  image: File | Blob;
  source_url?: string;
  source_platform?: string;
}

export function useCreateInspiration() {
  const queryClient = useQueryClient();
  const { data: session } = useSession();

  return useMutation({
    mutationFn: async ({ image, source_url, source_platform }: CreateInspirationInput) => {
      const token = session?.accessToken || getAccessToken();
      const headers: Record<string, string> = {};
      if (token) {
        headers['Authorization'] = `Bearer ${token}`;
      }

      const formData = new FormData();
      formData.append('image', image);
      if (source_url) formData.append('source_url', source_url);
      if (source_platform) formData.append('source_platform', source_platform);

      let response: Response;
      try {
        // Use the Next.js proxy path for client-side requests
        response = await fetch('/api/v1/inspirations', {
          method: 'POST',
          body: formData,
          credentials: 'include',
          headers,
        });
      } catch {
        if (!navigator.onLine) {
          throw new NetworkError('You appear to be offline. Please check your connection.');
        }
        throw new NetworkError('Unable to connect to server. Please try again.');
      }

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new ApiError(
          typeof data.detail === 'string' ? data.detail : 'Failed to save inspiration',
          response.status,
          data
        );
      }

      return response.json() as Promise<Inspiration>;
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['inspirations'] });
    },
  });
}

export function useReanalyzeInspiration() {
  const queryClient = useQueryClient();
  const { data: session } = useSession();

  return useMutation({
    mutationFn: async (id: string) => {
      if (session?.accessToken) {
        setAccessToken(session.accessToken as string);
      }
      return api.post<Inspiration>(`/inspirations/${id}/reanalyze`);
    },
    onSuccess: (_, id) => {
      queryClient.invalidateQueries({ queryKey: ['inspirations'] });
      queryClient.invalidateQueries({ queryKey: ['inspiration', id] });
      queryClient.invalidateQueries({ queryKey: ['inspiration-matches', id] });
    },
  });
}

export function useDeleteInspiration() {
  const queryClient = useQueryClient();
  const { data: session } = useSession();

  return useMutation({
    mutationFn: async (id: string) => {
      if (session?.accessToken) {
        setAccessToken(session.accessToken as string);
      }
      return api.delete(`/inspirations/${id}`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['inspirations'] });
    },
  });
}
