/** Reading a file that the owner chose, as text. It stays in the browser until it is sent. */

const MOST_BYTES = 1_000_000

/**
 * @param {File} file
 * @returns {Promise<string>}
 * @throws {Error} with words for the owner
 */
export async function readTable(file) {
  if (file.size > MOST_BYTES) throw new Error('This file is too large for a list of customers.')
  const bytes = new Uint8Array(await file.arrayBuffer())
  // Excel's own files are zip archives ("PK") or an older binary format
  const isExcel =
    (bytes[0] === 0x50 && bytes[1] === 0x4b) || (bytes[0] === 0xd0 && bytes[1] === 0xcf)
  if (isExcel) {
    throw new Error(
      'This is an Excel file. Open it, select the table and copy it here, or save it as CSV first.',
    )
  }
  try {
    return new TextDecoder('utf-8', { fatal: true }).decode(bytes)
  } catch {
    // Older programs on Windows write CSV this way
    return new TextDecoder('windows-1252').decode(bytes)
  }
}
