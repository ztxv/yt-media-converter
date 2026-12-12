import { useState } from "react";
import type { Field, MediaMetadata, Preferences, Tags } from "@/lib/converter-api";
import { Input } from "@/components/ui/input";

const labels = {
  title: "Title", artist: "Artist", album: "Album", album_artist: "Album artist",
  genre: "Genre", year: "Release year", track: "Track number", disc: "Disc number",
};

export default function MusicEditor({ meta, preferences, edits, onEdit, removed, onRemove, settings }: {
  meta: MediaMetadata | null | undefined;
  preferences: Preferences;
  edits: Tags;
  onEdit: (key: Field, value: string) => void;
  removed: boolean;
  onRemove: (removed: boolean) => void;
  settings: () => void;
}) {
  const [broken, setBroken] = useState(false);
  const values = { ...(preferences.cleanup ? meta?.tags : meta?.uncleaned), ...edits };
  const status = !preferences.embed ? "Metadata disabled" : meta === undefined ? "Looking up track details…"
    : !meta ? "Preview unavailable. You can still edit or convert."
    : !values.artist || !values.title ? "Some details are missing. All fields are optional." : "Track details";
  function field(key: Field) {
    const numeric = ["year", "track", "disc"].includes(key);
    return <label key={key} className="min-w-0 space-y-1 text-xs text-zinc-300">
      <span>{labels[key]}</span>
      {edits[key] === undefined && meta?.inferred?.includes(key) && values[key] &&
        <span className="ml-2 text-[11px] text-zinc-400">Suggested</span>}
      <Input value={values[key] ?? ""} placeholder="Optional" autoComplete="off"
        inputMode={numeric ? "numeric" : "text"} maxLength={numeric ? 4 : 300}
        pattern={numeric ? key === "year" ? "[1-9][0-9]{3}" : "[1-9][0-9]{0,3}" : undefined}
        title={numeric ? key === "year" ? "Enter a four-digit year" : "Enter 1 to 9999" : undefined}
        onChange={event => onEdit(key, event.target.value)}
        className="h-10 rounded-lg border-white/10 bg-[#101012] text-sm text-white placeholder:text-zinc-600 focus-visible:border-[var(--accent)]" />
    </label>;
  }
  return <section aria-label="MP3 metadata" className="space-y-3 rounded-xl border border-white/10 bg-white/[0.02] p-3 text-xs">
    <div className="flex items-center justify-between gap-2">
      <span role="status" className="font-medium text-zinc-200">{status}</span>
      <button type="button" className="shrink-0 text-zinc-400 underline underline-offset-4 hover:text-white" onClick={settings}>Tag settings</button>
    </div>
    {preferences.embed && <>
      <div className="grid gap-3 sm:grid-cols-2">{field("title")}{field("artist")}</div>
      <details>
        <summary className="cursor-pointer text-zinc-300">Album, release year and more</summary>
        <div className="mt-3 grid grid-cols-2 gap-3">{(Object.keys(labels) as Field[]).slice(2).map(field)}</div>
      </details>
      <div className="flex items-center gap-3 border-t border-white/10 pt-3 text-zinc-400">
        {meta?.thumbnail_url && !removed && !broken &&
          <img src={meta.thumbnail_url} alt="Source video thumbnail" referrerPolicy="no-referrer" onError={() => setBroken(true)}
            className="h-12 w-20 rounded-lg bg-black object-contain" />}
        <span className="flex-1">{!preferences.artwork ? "Artwork disabled" : removed ? "Thumbnail removed" :
          broken || meta === null ? "Thumbnail preview unavailable" : meta ? "Use video thumbnail as artwork" : "Checking thumbnail…"}</span>
        {preferences.artwork && <button type="button" onClick={() => onRemove(!removed)}
          className="text-zinc-300 underline underline-offset-4 hover:text-white">{removed ? "Restore" : "Remove"}</button>}
      </div>
    </>}
  </section>;
}
