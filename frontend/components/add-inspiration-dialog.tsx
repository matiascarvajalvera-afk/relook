'use client';

import { useState, useCallback, useEffect } from 'react';
import { useDropzone } from 'react-dropzone';
import { Upload, X, Loader2, Link2, Info } from 'lucide-react';
import { toast } from 'sonner';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Badge } from '@/components/ui/badge';
import { useCreateInspiration } from '@/lib/hooks/use-inspirations';
import { detectSourcePlatform, PLATFORM_LABELS } from '@/lib/inspirations';
import { getErrorMessage } from '@/lib/api';

interface AddInspirationDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Prefill the source URL (e.g. from the OS share sheet landing on ?url=). */
  initialUrl?: string;
}

export function AddInspirationDialog({ open, onOpenChange, initialUrl }: AddInspirationDialogProps) {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [sourceUrl, setSourceUrl] = useState('');

  const createInspiration = useCreateInspiration();
  const platform = detectSourcePlatform(sourceUrl);

  // Prefill URL when opened from a share/deep-link
  useEffect(() => {
    if (open && initialUrl) {
      setSourceUrl(initialUrl);
    }
  }, [open, initialUrl]);

  const setImageFile = useCallback((nextFile: File) => {
    setFile(nextFile);
    const reader = new FileReader();
    reader.onloadend = () => {
      setPreview(reader.result as string);
    };
    reader.readAsDataURL(nextFile);
  }, []);

  const onDrop = useCallback(
    (acceptedFiles: File[]) => {
      const dropped = acceptedFiles[0];
      if (dropped) setImageFile(dropped);
    },
    [setImageFile]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'image/*': ['.jpeg', '.jpg', '.png', '.webp', '.heic', '.heif'],
    },
    maxFiles: 1,
    multiple: false,
  });

  // Allow pasting a screenshot (or an image copied from anywhere) while the dialog is open
  useEffect(() => {
    if (!open) return;
    const handlePaste = (e: ClipboardEvent) => {
      const item = Array.from(e.clipboardData?.items ?? []).find((i) =>
        i.type.startsWith('image/')
      );
      const pasted = item?.getAsFile();
      if (pasted) {
        e.preventDefault();
        setImageFile(pasted);
      }
    };
    window.addEventListener('paste', handlePaste);
    return () => window.removeEventListener('paste', handlePaste);
  }, [open, setImageFile]);

  const resetForm = () => {
    setFile(null);
    setPreview(null);
    setSourceUrl('');
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;

    try {
      await createInspiration.mutateAsync({
        image: file,
        source_url: sourceUrl.trim() || undefined,
        source_platform: sourceUrl.trim() ? platform : undefined,
      });
      toast.success('Inspiration saved — analyzing the look...');
      resetForm();
      onOpenChange(false);
    } catch (error) {
      toast.error(getErrorMessage(error, 'Failed to save inspiration'));
    }
  };

  const handleOpenChange = (nextOpen: boolean) => {
    if (!nextOpen) resetForm();
    onOpenChange(nextOpen);
  };

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Add inspiration</DialogTitle>
          <DialogDescription>
            Save an outfit you love and see how to recreate it from your wardrobe.
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={handleSubmit} className="space-y-4">
          {preview ? (
            <div className="relative overflow-hidden rounded-lg border bg-muted">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={preview} alt="Inspiration preview" className="max-h-72 w-full object-contain" />
              <Button
                type="button"
                variant="secondary"
                size="icon"
                className="absolute top-2 right-2 h-7 w-7"
                onClick={() => {
                  setFile(null);
                  setPreview(null);
                }}
              >
                <X className="h-4 w-4" />
              </Button>
            </div>
          ) : (
            <div
              {...getRootProps()}
              className={`flex cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed p-8 text-center transition-colors ${
                isDragActive ? 'border-primary bg-primary/5' : 'border-muted-foreground/25 hover:border-primary/50'
              }`}
            >
              <input {...getInputProps()} />
              <Upload className="h-8 w-8 text-muted-foreground" />
              <p className="text-sm font-medium">
                Drop a screenshot here, click to browse, or paste an image
              </p>
              <p className="text-xs text-muted-foreground">JPEG, PNG, WebP or HEIC</p>
            </div>
          )}

          <div className="space-y-2">
            <Label htmlFor="inspiration-source-url">Source link (optional)</Label>
            <div className="relative">
              <Link2 className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                id="inspiration-source-url"
                type="url"
                placeholder="https://www.instagram.com/p/..."
                value={sourceUrl}
                onChange={(e) => setSourceUrl(e.target.value)}
                className="pl-9 pr-24"
              />
              {sourceUrl.trim() && platform && (
                <Badge variant="secondary" className="absolute right-2 top-1/2 -translate-y-1/2 capitalize">
                  {PLATFORM_LABELS[platform]}
                </Badge>
              )}
            </div>
          </div>

          <p className="flex items-start gap-1.5 text-xs text-muted-foreground">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            Share or screenshot: upload your own screenshot — the link is stored for attribution
            only and nothing is fetched from Instagram, TikTok or Pinterest.
          </p>

          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => handleOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={!file || createInspiration.isPending}>
              {createInspiration.isPending ? (
                <>
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  Saving...
                </>
              ) : (
                'Save inspiration'
              )}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
