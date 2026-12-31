import {
  buildSetlistShareUrl,
  moveSetlistItem,
  parseSetlistParam,
  serializeSetlist,
} from './setlist.js';

describe('setlist helpers', () => {
  test('serializes and parses setlist deduplicating and filtering invalid IDs', () => {
    const valid = new Set(['1', '90-1', '395']);
    const raw = serializeSetlist(['1', '90-1', '395']);
    expect(raw).toBe('1,90-1,395');
    expect(parseSetlistParam('1, 90-1, 1, 999, 395', valid)).toEqual(['1', '90-1', '395']);
  });

  test('reorders items without mutating original array', () => {
    const orig = ['1', '2', '3'];
    expect(moveSetlistItem(orig, 2, 0)).toEqual(['3', '1', '2']);
    expect(orig).toEqual(['1', '2', '3']);
  });

  test('builds clean shareable hash URL', () => {
    const url = buildSetlistShareUrl('https://vndrgrhrd.github.io/livro-canto-ieclb/#/lci/2', ['1', '90-1', '395']);
    expect(url).toBe('https://vndrgrhrd.github.io/livro-canto-ieclb/#/?repertorio=1%2C90-1%2C395');
  });
});
