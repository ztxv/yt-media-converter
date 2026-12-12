import type { AudioQuality, Format, VideoQuality } from "@/components/SettingsDrawer";

export type Field = "title" | "artist" | "album" | "album_artist" | "genre" | "year" | "track" | "disc";
export type Tags = Partial<Record<Field, string>>;
export interface Preferences { embed: boolean; artwork: boolean; cleanup: boolean }
export interface Music extends Preferences { edits: Tags }
export interface MediaMetadata {
  title: string; thumbnail_url: string; tags?: Tags; uncleaned?: Tags;
  inferred?: Field[]; duration?: number; release_date?: string;
}
export interface JobRequest { url: string; format: Format; audio_quality: AudioQuality; video_quality: VideoQuality; music?: Music }
export interface JobStatus { status: "preparing" | "downloading" | "processing" | "ready" | "error"; progress: number | null; error: string | null; result?: string; title?: string }
export interface JobFile { blob: Blob; filename: string }

/** Everything the page needs from a converter. Methods reject with an Error whose message is safe to show. */
export interface ConverterApi {
  fetchMetadata(url: string): Promise<MediaMetadata | null>;
  createJob(request: JobRequest): Promise<string>;
  getJob(id: string): Promise<JobStatus>;
  fetchFile(id: string, fallbackName: string): Promise<JobFile>;
}
