'use client';

import { useState, useEffect } from 'react';
import Image from 'next/image';
import Link from 'next/link';
import { useSearchParams, useRouter } from 'next/navigation';
import { Plus, Loader2, AlertCircle, Lightbulb, RefreshCw, Shirt } from 'lucide-react';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import { Pagination } from '@/components/pagination';
import { AddInspirationDialog } from '@/components/add-inspiration-dialog';
import { useInspirations, useReanalyzeInspiration } from '@/lib/hooks/use-inspirations';
import { PLATFORM_LABELS } from '@/lib/inspirations';
import { Inspiration } from '@/lib/types';

function InspirationCard({
  inspiration,
  onRetry,
}: {
  inspiration: Inspiration;
  onRetry: (id: string) => void;
}) {
  const isAnalyzing = inspiration.status === 'pending' || inspiration.status === 'processing';
  const isFailed = inspiration.status === 'failed';
  const imageUrl = inspiration.thumbnail_url || inspiration.medium_url || inspiration.image_url;
  const garmentCount = inspiration.garments?.length ?? 0;

  return (
    <Link href={`/dashboard/inspirations/${inspiration.id}`} className="block">
      <Card className="group overflow-hidden cursor-pointer transition-all hover:shadow-md">
        <div className="relative aspect-[3/4] bg-muted">
          {imageUrl ? (
            <Image
              src={imageUrl}
              alt="Outfit inspiration"
              fill
              className="object-cover"
              sizes="(max-width: 640px) 50vw, (max-width: 768px) 33vw, (max-width: 1024px) 25vw, 20vw"
            />
          ) : (
            <div className="flex h-full w-full items-center justify-center text-muted-foreground">
              <Lightbulb className="h-8 w-8" />
            </div>
          )}
          {inspiration.source_platform && (
            <Badge
              variant="secondary"
              className="absolute top-2 left-2 z-10 bg-background/80 backdrop-blur-sm capitalize"
            >
              {PLATFORM_LABELS[inspiration.source_platform] ?? inspiration.source_platform}
            </Badge>
          )}
          {isAnalyzing && (
            <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 bg-black/60">
              <Loader2 className="h-6 w-6 animate-spin text-white" />
              <span className="text-xs font-medium text-white">Analyzing look...</span>
            </div>
          )}
          {isFailed && (
            <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 bg-black/60 p-2">
              <AlertCircle className="h-6 w-6 text-red-400" />
              <span className="text-center text-xs font-medium text-white">Analysis failed</span>
              <Button
                size="sm"
                variant="secondary"
                className="h-7 text-xs"
                onClick={(e) => {
                  e.preventDefault();
                  e.stopPropagation();
                  onRetry(inspiration.id);
                }}
              >
                <RefreshCw className="mr-1 h-3 w-3" />
                Retry
              </Button>
            </div>
          )}
        </div>
        <CardContent className="p-3">
          {inspiration.status === 'ready' ? (
            <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <Shirt className="h-3.5 w-3.5" />
              {garmentCount > 0
                ? `${garmentCount} garment${garmentCount !== 1 ? 's' : ''} detected`
                : 'No garments detected'}
            </p>
          ) : (
            <p className="text-xs capitalize text-muted-foreground">{inspiration.status}</p>
          )}
        </CardContent>
      </Card>
    </Link>
  );
}

function InspirationCardSkeleton() {
  return (
    <Card className="overflow-hidden">
      <Skeleton className="aspect-[3/4]" />
      <CardContent className="p-3">
        <Skeleton className="h-3 w-2/3" />
      </CardContent>
    </Card>
  );
}

function EmptyInspirations({ onAddClick }: { onAddClick: () => void }) {
  return (
    <div className="flex flex-col items-center justify-center px-4 py-16 text-center">
      <div className="mb-4 rounded-full bg-muted p-6">
        <Lightbulb className="h-12 w-12 text-muted-foreground" />
      </div>
      <h3 className="mb-2 text-lg font-semibold">No inspirations yet</h3>
      <p className="mb-6 max-w-sm text-muted-foreground">
        Screenshot an outfit you love on Instagram, TikTok or Pinterest, save it here, and
        recreate the look from clothes you already own.
      </p>
      <Button onClick={onAddClick}>
        <Plus className="mr-2 h-4 w-4" />
        Add First Inspiration
      </Button>
    </div>
  );
}

const PAGE_SIZE = 20;

export default function InspirationsPage() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const [addDialogOpen, setAddDialogOpen] = useState(false);
  const [initialUrl, setInitialUrl] = useState<string | undefined>(undefined);
  const [page, setPage] = useState(1);

  const { data, isLoading, error } = useInspirations(page, PAGE_SIZE);
  const reanalyze = useReanalyzeInspiration();

  // Handle deep-links from the PWA share flow: ?add=1&url=... opens the dialog prefilled;
  // ?share=error|unauthenticated surfaces what went wrong during a native share.
  useEffect(() => {
    const share = searchParams.get('share');
    if (share === 'error') {
      toast.error('Sharing failed. Please add the inspiration manually.');
    } else if (share === 'unauthenticated') {
      toast.error('Please sign in, then share again.');
    }
    if (searchParams.get('add') === '1') {
      setInitialUrl(searchParams.get('url') || undefined);
      setAddDialogOpen(true);
    }
    if (share || searchParams.get('add')) {
      router.replace('/dashboard/inspirations', { scroll: false });
    }
  }, [searchParams]); // eslint-disable-line react-hooks/exhaustive-deps

  const inspirations = data?.inspirations || [];
  const total = data?.total || 0;
  const analyzingCount = inspirations.filter(
    (i) => i.status === 'pending' || i.status === 'processing'
  ).length;
  const failedCount = inspirations.filter((i) => i.status === 'failed').length;

  const handleRetry = (id: string) => {
    reanalyze.mutate(id, {
      onError: () => toast.error('Failed to queue re-analysis'),
    });
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0">
          <div className="flex items-center justify-between gap-3 sm:justify-start">
            <h1 className="text-2xl font-bold tracking-tight">Inspirations</h1>
            <Button onClick={() => setAddDialogOpen(true)} className="sm:hidden" size="sm">
              <Plus className="h-4 w-4" />
            </Button>
          </div>
          <p className="text-sm text-muted-foreground">
            {total} saved look{total !== 1 ? 's' : ''} to recreate from your wardrobe
          </p>
          {(analyzingCount > 0 || failedCount > 0) && (
            <div className="mt-2 flex items-center gap-2">
              {analyzingCount > 0 && (
                <Badge variant="secondary" className="gap-1 text-xs">
                  <Loader2 className="h-3 w-3 animate-spin" />
                  {analyzingCount} analyzing
                </Badge>
              )}
              {failedCount > 0 && (
                <Badge variant="destructive" className="gap-1 text-xs">
                  <AlertCircle className="h-3 w-3" />
                  {failedCount} failed
                </Badge>
              )}
            </div>
          )}
        </div>
        <Button onClick={() => setAddDialogOpen(true)} className="hidden sm:flex">
          <Plus className="mr-2 h-4 w-4" />
          Add Inspiration
        </Button>
      </div>

      {error ? (
        <div className="py-8 text-center">
          <p className="text-destructive">Failed to load inspirations. Please try again.</p>
          <Button variant="outline" className="mt-4" onClick={() => window.location.reload()}>
            Retry
          </Button>
        </div>
      ) : isLoading ? (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
          {Array.from({ length: 10 }).map((_, i) => (
            <InspirationCardSkeleton key={i} />
          ))}
        </div>
      ) : inspirations.length === 0 ? (
        <EmptyInspirations onAddClick={() => setAddDialogOpen(true)} />
      ) : (
        <>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
            {inspirations.map((inspiration) => (
              <InspirationCard
                key={inspiration.id}
                inspiration={inspiration}
                onRetry={handleRetry}
              />
            ))}
          </div>
          <Pagination
            page={page}
            pageSize={PAGE_SIZE}
            total={total}
            onPageChange={setPage}
          />
        </>
      )}

      <AddInspirationDialog
        open={addDialogOpen}
        onOpenChange={setAddDialogOpen}
        initialUrl={initialUrl}
      />
    </div>
  );
}
