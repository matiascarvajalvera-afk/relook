'use client';

import { useState } from 'react';
import Image from 'next/image';
import Link from 'next/link';
import { useParams, useRouter } from 'next/navigation';
import {
  ArrowLeft,
  Loader2,
  AlertCircle,
  RefreshCw,
  Trash2,
  ExternalLink,
  ShoppingBag,
  Sparkles,
} from 'lucide-react';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog';
import {
  useInspiration,
  useInspirationMatches,
  useReanalyzeInspiration,
  useDeleteInspiration,
} from '@/lib/hooks/use-inspirations';
import { PLATFORM_LABELS, scoreBadgeClass } from '@/lib/inspirations';
import { getErrorMessage } from '@/lib/api';
import {
  CLOTHING_COLORS,
  GarmentMatch,
  GarmentMatchGroup,
  InspirationGarment,
} from '@/lib/types';

function garmentTitle(garment: InspirationGarment): string {
  const base = garment.subtype || garment.type;
  return base.replace(/-/g, ' ');
}

function GarmentAttributeChips({ garment }: { garment: InspirationGarment }) {
  const colorInfo = CLOTHING_COLORS.find((c) => c.value === garment.primary_color);
  const attributes = [
    garment.pattern,
    garment.material,
    ...(garment.style ?? []),
    garment.formality,
  ].filter((a): a is string => !!a);

  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {garment.primary_color && (
        <Badge variant="outline" className="gap-1.5 capitalize">
          <span
            className="h-2.5 w-2.5 rounded-full border"
            style={{ backgroundColor: colorInfo?.hex }}
          />
          {garment.primary_color.replace(/-/g, ' ')}
        </Badge>
      )}
      {attributes.map((attr) => (
        <Badge key={attr} variant="outline" className="capitalize">
          {attr.replace(/-/g, ' ')}
        </Badge>
      ))}
    </div>
  );
}

function MatchCard({ match }: { match: GarmentMatch }) {
  const { item, score } = match;
  const imageUrl = item.thumbnail_url || item.image_url;

  return (
    <Link
      href={`/dashboard/wardrobe?item=${item.id}`}
      className="w-32 shrink-0 sm:w-36"
      title={item.name || item.type}
    >
      <Card className="group overflow-hidden transition-all hover:shadow-md">
        <div className="relative aspect-square bg-muted">
          {imageUrl ? (
            <Image
              src={imageUrl}
              alt={item.name || item.type}
              fill
              className="object-cover"
              sizes="144px"
            />
          ) : (
            <div className="flex h-full w-full items-center justify-center text-xs capitalize text-muted-foreground">
              {item.type}
            </div>
          )}
          <span
            className={`absolute bottom-1.5 right-1.5 rounded-full px-2 py-0.5 text-[11px] font-bold tabular-nums shadow-sm ${scoreBadgeClass(score)}`}
          >
            {Math.round(score * 100)}%
          </span>
        </div>
        <CardContent className="p-2">
          <p className="truncate text-xs font-medium capitalize">
            {item.name || item.type.replace(/-/g, ' ')}
          </p>
        </CardContent>
      </Card>
    </Link>
  );
}

function MissingPieceCard({ garment }: { garment: InspirationGarment }) {
  return (
    <div className="flex items-start gap-3 rounded-lg border-2 border-dashed bg-muted/30 p-4">
      <div className="rounded-full bg-muted p-2.5">
        <ShoppingBag className="h-5 w-5 text-muted-foreground" />
      </div>
      <div className="min-w-0">
        <p className="text-sm font-semibold">Missing piece</p>
        <p className="mt-0.5 text-sm text-muted-foreground">
          {garment.description ||
            `Nothing in your wardrobe closely matches this ${garmentTitle(garment)}.`}
        </p>
        <p className="mt-1 text-xs text-muted-foreground">
          Add something similar to your wardrobe to complete this look.
        </p>
      </div>
    </div>
  );
}

function GarmentSection({ group, index }: { group: GarmentMatchGroup; index: number }) {
  const { garment, matches, gap } = group;

  return (
    <section aria-label={garmentTitle(garment)} className="space-y-3">
      <div className="space-y-1.5">
        <div className="flex items-baseline gap-2">
          <span className="text-xs font-bold tabular-nums text-muted-foreground">
            {String(index + 1).padStart(2, '0')}
          </span>
          <h3 className="text-base font-semibold capitalize">{garmentTitle(garment)}</h3>
          {gap && (
            <Badge variant="outline" className="border-amber-500/50 text-amber-600">
              Gap
            </Badge>
          )}
        </div>
        <GarmentAttributeChips garment={garment} />
        {garment.description && (
          <p className="text-sm text-muted-foreground">{garment.description}</p>
        )}
      </div>

      {gap ? (
        <MissingPieceCard garment={garment} />
      ) : matches.length > 0 ? (
        <div className="-mx-1 flex gap-3 overflow-x-auto px-1 pb-2">
          {matches.map((match) => (
            <MatchCard key={match.item.id} match={match} />
          ))}
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">No matching items found.</p>
      )}
    </section>
  );
}

function AnalyzingState() {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-16 text-center">
      <Loader2 className="h-8 w-8 animate-spin text-primary" />
      <p className="text-sm font-medium">Analyzing this look...</p>
      <p className="max-w-xs text-xs text-muted-foreground">
        We&apos;re detecting the garments in your inspiration and matching them against your
        wardrobe.
      </p>
    </div>
  );
}

function MatchesSkeleton() {
  return (
    <div className="space-y-8">
      {Array.from({ length: 2 }).map((_, i) => (
        <div key={i} className="space-y-3">
          <Skeleton className="h-5 w-40" />
          <Skeleton className="h-4 w-64" />
          <div className="flex gap-3">
            {Array.from({ length: 3 }).map((_, j) => (
              <Skeleton key={j} className="h-40 w-32 shrink-0 sm:w-36" />
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

export default function InspirationDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const inspirationId = params.id;
  const [deleteConfirmOpen, setDeleteConfirmOpen] = useState(false);

  const { data: inspiration, isLoading, error } = useInspiration(inspirationId);
  const isReady = inspiration?.status === 'ready';
  const isAnalyzing =
    inspiration?.status === 'pending' || inspiration?.status === 'processing';
  const isFailed = inspiration?.status === 'failed';

  const { data: matchGroups, isLoading: matchesLoading } = useInspirationMatches(
    inspirationId,
    isReady
  );
  const reanalyze = useReanalyzeInspiration();
  const deleteInspiration = useDeleteInspiration();

  const handleReanalyze = () => {
    reanalyze.mutate(inspirationId, {
      onSuccess: () => toast.success('Re-analysis queued'),
      onError: (err) => toast.error(getErrorMessage(err, 'Failed to queue re-analysis')),
    });
  };

  const handleDelete = async () => {
    try {
      await deleteInspiration.mutateAsync(inspirationId);
      toast.success('Inspiration deleted');
      router.push('/dashboard/inspirations');
    } catch (err) {
      toast.error(getErrorMessage(err, 'Failed to delete inspiration'));
    }
  };

  if (isLoading) {
    return (
      <div className="grid gap-8 lg:grid-cols-[minmax(0,380px)_1fr]">
        <Skeleton className="aspect-[3/4] w-full rounded-lg" />
        <MatchesSkeleton />
      </div>
    );
  }

  if (error || !inspiration) {
    return (
      <div className="py-8 text-center">
        <p className="text-destructive">Failed to load this inspiration.</p>
        <Button variant="outline" className="mt-4" asChild>
          <Link href="/dashboard/inspirations">Back to inspirations</Link>
        </Button>
      </div>
    );
  }

  const imageUrl =
    inspiration.medium_url || inspiration.image_url || inspiration.thumbnail_url;
  const gapCount = matchGroups?.filter((g) => g.gap).length ?? 0;
  const garmentCount = matchGroups?.length ?? inspiration.garments?.length ?? 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex min-w-0 items-center gap-3">
          <Button variant="ghost" size="icon" className="shrink-0" asChild>
            <Link href="/dashboard/inspirations" aria-label="Back to inspirations">
              <ArrowLeft className="h-5 w-5" />
            </Link>
          </Button>
          <div className="min-w-0">
            <h1 className="flex items-center gap-2 text-2xl font-bold tracking-tight">
              Recreate this look
            </h1>
            {isReady && garmentCount > 0 && (
              <p className="text-sm text-muted-foreground">
                {garmentCount} garment{garmentCount !== 1 ? 's' : ''} detected
                {gapCount > 0 &&
                  ` · ${gapCount} missing piece${gapCount !== 1 ? 's' : ''}`}
              </p>
            )}
          </div>
        </div>
        <div className="flex shrink-0 gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={handleReanalyze}
            disabled={reanalyze.isPending || isAnalyzing}
          >
            {reanalyze.isPending ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <RefreshCw className="mr-2 h-4 w-4" />
            )}
            Reanalyze
          </Button>
          <Button
            variant="outline"
            size="sm"
            className="text-destructive hover:text-destructive"
            onClick={() => setDeleteConfirmOpen(true)}
            disabled={deleteInspiration.isPending}
          >
            <Trash2 className="mr-2 h-4 w-4" />
            Delete
          </Button>
        </div>
      </div>

      <div className="grid gap-8 lg:grid-cols-[minmax(0,380px)_1fr]">
        {/* Inspiration hero */}
        <div className="space-y-3 lg:sticky lg:top-6 lg:self-start">
          <div className="relative overflow-hidden rounded-lg border bg-muted">
            {imageUrl ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={imageUrl} alt="Outfit inspiration" className="w-full object-contain" />
            ) : (
              <div className="flex aspect-[3/4] items-center justify-center text-muted-foreground">
                <Sparkles className="h-8 w-8" />
              </div>
            )}
            {inspiration.source_platform && (
              <Badge
                variant="secondary"
                className="absolute top-2 left-2 bg-background/80 backdrop-blur-sm capitalize"
              >
                {PLATFORM_LABELS[inspiration.source_platform] ?? inspiration.source_platform}
              </Badge>
            )}
          </div>
          {inspiration.source_url && (
            <a
              href={inspiration.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-1.5 text-xs text-muted-foreground underline-offset-2 hover:text-foreground hover:underline"
            >
              <ExternalLink className="h-3.5 w-3.5 shrink-0" />
              <span className="truncate">{inspiration.source_url}</span>
            </a>
          )}
        </div>

        {/* Per-garment matches */}
        <div>
          {isAnalyzing ? (
            <AnalyzingState />
          ) : isFailed ? (
            <div className="flex flex-col items-center justify-center gap-3 py-16 text-center">
              <AlertCircle className="h-8 w-8 text-destructive" />
              <p className="text-sm font-medium">Analysis failed</p>
              <p className="max-w-xs text-xs text-muted-foreground">
                We couldn&apos;t detect garments in this image. Try re-analyzing or upload a
                clearer screenshot.
              </p>
              <Button size="sm" onClick={handleReanalyze} disabled={reanalyze.isPending}>
                <RefreshCw className="mr-2 h-4 w-4" />
                Try again
              </Button>
            </div>
          ) : matchesLoading ? (
            <MatchesSkeleton />
          ) : !matchGroups || matchGroups.length === 0 ? (
            <div className="py-16 text-center">
              <p className="text-sm text-muted-foreground">
                No garments were detected in this inspiration.
              </p>
            </div>
          ) : (
            <div className="space-y-8">
              {matchGroups.map((group, index) => (
                <GarmentSection key={group.garment.id} group={group} index={index} />
              ))}
            </div>
          )}
        </div>
      </div>

      <AlertDialog open={deleteConfirmOpen} onOpenChange={setDeleteConfirmOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete this inspiration?</AlertDialogTitle>
            <AlertDialogDescription>
              This will remove the saved look and its matches. Your wardrobe items are not
              affected.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
              onClick={handleDelete}
            >
              Delete
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
