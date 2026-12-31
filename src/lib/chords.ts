import ChordSheetJS from 'chordsheetjs';
import type { Song } from 'chordsheetjs';

const { ChordLyricsPair, Comment, Tag } = ChordSheetJS;

export interface RenderedChordPair {
  chords: string;
  lyrics: string;
}

export interface RenderedLine {
  type: 'chord-lyrics' | 'comment' | 'empty';
  pairs: RenderedChordPair[];
  chordLine?: string;
  lyricLine?: string;
  comment?: string;
}

export function formatOverlineLine(pairs: RenderedChordPair[]): {
  chordLine: string;
  lyricLine: string;
} {
  let chordLine = '';
  let lyricLine = '';

  for (const pair of pairs) {
    const targetCol = lyricLine.length;
    if (pair.chords) {
      if (chordLine.length < targetCol) {
        chordLine += ' '.repeat(targetCol - chordLine.length);
      } else if (chordLine.length > 0 && !chordLine.endsWith(' ')) {
        chordLine += ' ';
      }
      chordLine += pair.chords;
    }
    lyricLine += pair.lyrics;
  }

  return { chordLine: chordLine.trimEnd(), lyricLine };
}

export interface RenderedParagraph {
  type: 'verse' | 'chorus' | 'none';
  lines: RenderedLine[];
}

export interface ParsedChordSheet {
  title: string | null;
  subtitle: string | null;
  originalKey: string | null;
  displayKey: string | null;
  isDraft: boolean;
  paragraphs: RenderedParagraph[];
  plainLyrics: string;
}

const FLAT_KEYS = new Set(['F', 'Bb', 'Eb', 'Ab', 'Db', 'Gb', 'Dm', 'Gm', 'Cm', 'Fm', 'Bbm', 'Ebm']);

export function parseChordPro(raw: string): Song {
  const parser = new ChordSheetJS.ChordProParser();
  return parser.parse(raw);
}

export function transposeSong(song: Song, semitones: number): Song {
  const normalized = ((semitones % 12) + 12) % 12;
  if (normalized === 0) return song;
  const transposed = song.transpose(normalized);
  const newKey = transposed.key;
  if (newKey && FLAT_KEYS.has(newKey)) {
    return transposed.useModifier('b');
  }
  return transposed.useModifier('#');
}

export function isDraftSong(song: Song): boolean {
  const status = song.metadata.getSingle('status');
  return typeof status === 'string' && status.toLowerCase() === 'draft';
}

export function renderChordSheet(raw: string, semitones = 0): ParsedChordSheet {
  const baseSong = parseChordPro(raw);
  const song = transposeSong(baseSong, semitones);

  const paragraphs: RenderedParagraph[] = [];
  const plainLines: string[] = [];

  for (const para of song.paragraphs) {
    const pType =
      para.type === 'chorus' || para.lines.some((l) => l.type === 'chorus')
        ? 'chorus'
        : para.type === 'verse'
          ? 'verse'
          : 'none';
    const renderedLines: RenderedLine[] = [];

    for (const line of para.lines) {
      if (line.isEmpty()) {
        renderedLines.push({ type: 'empty', pairs: [] });
        continue;
      }

      const pairs: RenderedChordPair[] = [];
      let commentText: string | null = null;

      for (const item of line.items) {
        if (item instanceof ChordLyricsPair) {
          pairs.push({
            chords: item.chords ?? '',
            lyrics: item.lyrics ?? '',
          });
        } else if (item instanceof Comment) {
          commentText = item.content;
        } else if (item instanceof Tag) {
          if (item.name === 'comment' || item.name === 'c') {
            commentText = item.value;
          }
        }
      }

      if (commentText && pairs.length === 0) {
        renderedLines.push({ type: 'comment', pairs: [], comment: commentText });
      } else if (pairs.length > 0) {
        const { chordLine, lyricLine } = formatOverlineLine(pairs);
        renderedLines.push({ type: 'chord-lyrics', pairs, chordLine, lyricLine });
        const trimmed = lyricLine.trim();
        if (trimmed) plainLines.push(trimmed);
      }
    }

    if (renderedLines.length > 0) {
      paragraphs.push({ type: pType, lines: renderedLines });
      plainLines.push('');
    }
  }

  return {
    title: song.title ?? null,
    subtitle: song.subtitle ?? null,
    originalKey: baseSong.key ?? null,
    displayKey: song.key ?? null,
    isDraft: isDraftSong(baseSong),
    paragraphs,
    plainLyrics: plainLines.join('\n').trim(),
  };
}
