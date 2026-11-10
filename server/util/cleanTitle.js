// Theatres decorate listings with series names, guests, formats and other
// extras ("Drunken Cinema: DIE HARD (1988) - Presented on 35mm!"). This strips
// that down to the film title(s) so the same film matches across theatres.
// cleanTitle() returns an array of { title, year } because double bills
// ("A + B") are two films. year is null when the listing doesn't give one.

// Series / programme labels that come before a colon. Matched against the
// whole prefix, case-insensitively. Add to this when a new one shows up.
const SERIES_PREFIXES = [
  'double feature',
  'community curation',
  'advance screening',
  'sing along',
  'supporter appreciation weekend',
  'restoration',
  'golden age',
  'staff pick',
  'slumber party',
  'the zone',
  'drawn in',
  'exhibition on screen',
  'grlish',
  'doc soup',
  'battle of the sexes',
  'accessibility in action',
  'viola desmond day',
]

// Listings that aren't films at all. Matched against the cleaned title,
// case-insensitively; cleanTitle() returns no films for them.
const NOT_FILMS = [
  'the saturday morning all-you-can-eat cereal cartoon party',
]

// A prefix containing one of these words is a programme, not part of a title
const SERIES_WORDS = /\b(fest|festival|presents|event|cinema|classics|series|screening|double feature)\b/i

// Text after a colon or a spaced dash that describes the screening, not the film
const EXTRA_INFO =
  /\b(anniversary|anniverary|restoration|premiere|presented on|35mm|70mm|4k|live in concert|experience|marathon|episodes?|season \d|in attendance|q&a|screening|edition)\b|!$/i

// Parenthetical notes that are never part of a title
const EXTRA_PARENS =
  /\((?:[^()]*(?:\b(?:shorts|gala|dubbed|subtitled|subtitles|virtual|edition|35mm|4k)\b|w\/e\.s\.t\.)[^()]*)\)/gi

// Real titles containing " with " followed by a capital letter
const WITH_IN_TITLE = /\b(dances with wolves|fire walk with me|two weeks with love|in bed with madonna)\b/i

const SMALL_WORDS = new Set([
  'a', 'an', 'and', 'as', 'at', 'but', 'by', 'for', 'in', 'of', 'on', 'or', 'the', 'to', 'vs',
])

// Some sites send "ś" with the backslash stripped, leaving "u015b"
const fixEscapes = (text) =>
  text.replace(/u([0-9a-f]{4})/gi, (match, hex) => {
    const code = parseInt(hex, 16)
    return /\d/.test(hex) && code >= 0x80 ? String.fromCharCode(code) : match
  })

const isUpper = (text) => {
  const letters = text.replace(/[^A-Za-z]/g, '')
  return letters.length > 0 && letters === letters.toUpperCase()
}

// "IN THE MOOD FOR LOVE" -> "In the Mood for Love"
const titleCase = (text) =>
  text
    .toLowerCase()
    .split(' ')
    .map((word, i, words) =>
      i > 0 && SMALL_WORDS.has(word) && !words[i - 1].endsWith(':')
        ? word
        : word.replace(/^(\W*)(\w)/, (m, p, c) => p + c.toUpperCase())
    )
    .join(' ')

const stripPrefix = (title) => {
  // "Curious Minds // The Odyssey"
  if (title.includes(' // ')) return title.split(' // ').pop()

  const colon = title.indexOf(':')
  if (colon === -1) return title
  const prefix = title.slice(0, colon).trim()
  const rest = title.slice(colon + 1).trim()
  if (!rest) return title

  const known = SERIES_PREFIXES.includes(prefix.toLowerCase()) || SERIES_WORDS.test(prefix)
  // Revue style: "Neon Dreams: MICHAEL CLAYTON" - mixed-case series, caps title
  const capsTitle = !isUpper(prefix) && isUpper(rest.split(/ - |\(/)[0])
  return known || capsTitle ? stripPrefix(rest) : title
}

const stripSuffixes = (title) => {
  let t = title
  // Guests: "The Room w/ Greg Sestero", "Fantastic Planet with Mark Jones",
  // "... With Special Guests In Attendance!"
  t = t.replace(/\s+w\/\s.*$/i, '')
  if (!WITH_IN_TITLE.test(t)) {
    t = t.replace(/\s+[-–—]?\s*with\s+(?=[A-Z]|recorded|special|director|live|guest).*$/, '')
    t = t.replace(/\s+[-–—]?\s*With\s+(special|guests?|director|live|q&a)\b.*$/i, '')
  }
  t = t.replace(/\s+feat\.\s.*$/i, '')
  t = t.replace(/\s+Director Q&A$/i, '')

  // Spaced dash: "Fly Away Home - 30th Anniversary", "Heated Rivalry - Episodes 1 & 2"
  // but keep "Breaking Dawn - Part 1"
  t = t.replace(/\s+[-–—]\s+(?!part\b)(.*)$/i, (match, after) =>
    EXTRA_INFO.test(after) || /^(toronto|season|episodes?)\b/i.test(after) ? '' : match
  )

  t = t.replace(/\(\s*(19|20)\d{2}\s*\)/g, '')
  t = t.replace(EXTRA_PARENS, '')

  // Trailing colon note: "Rocky: 50th Anniversary", "Zi: Toronto Premiere!"
  const colon = t.lastIndexOf(':')
  if (colon !== -1 && EXTRA_INFO.test(t.slice(colon + 1))) t = t.slice(0, colon)

  t = t.replace(/\s+(double bill|double feature|marathon)!?$/i, '')
  return t
}

const tidy = (text) =>
  text
    .replace(/\s+/g, ' ')
    .replace(/[\s:–—-]+$/, '')
    .trim()

// "Die Hard (1988)" -> 1988
const findYear = (text) => {
  const match = text.match(/\(\s*((?:19|20)\d{2})\s*\)/)
  return match ? Number(match[1]) : null
}

const cleanPart = (raw, hadPrefix) => {
  let part = tidy(stripSuffixes(tidy(raw)))
  part = tidy(part.replace(/\s*\(\s*\)/g, ''))
  // "FATHERLAND (Ojczyzna)": caps English title + original-language title
  if (hadPrefix) part = part.replace(/^([^()]+?)\s*\(([^()]+)\)$/, (m, main, alt) => (isUpper(main) && !isUpper(alt) ? main : m))
  return hadPrefix && isUpper(part) ? titleCase(part) : part
}

const cleanTitle = (raw) => {
  const original = tidy(fixEscapes(raw))
  const stripped = stripPrefix(original)
  // Titles left in caps after a series prefix was removed get title-cased
  const hadPrefix = stripped !== original

  // Double bills: "Notorious + To Catch a Thief", "BATMAN (1966) and X DOUBLE BILL!"
  const parts = /double bill/i.test(stripped) ? stripped.split(/\s+and\s+/i) : stripped.split(/\s+\+\s+/)

  const films = parts
    .map((part) => ({ title: cleanPart(part, hadPrefix), year: findYear(part) }))
    .filter((film) => film.title)

  const result = films.length ? films : [{ title: original, year: findYear(original) }]
  return result.filter((film) => !NOT_FILMS.includes(film.title.toLowerCase()))
}

module.exports = { cleanTitle }
