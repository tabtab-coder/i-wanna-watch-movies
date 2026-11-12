const fs = require('fs')
const { fn, col, where } = require('sequelize')

const { sequelize, connectToDatabase } = require('./util/db')
const { Theater, Film, Listing, Showtime } = require('./models')
const { cleanTitle } = require('./util/cleanTitle')
const { searchFilm } = require('./util/tmdb')

const parseTime = (text) => {
  const match = text.trim().match(/^(\d{1,2})(?::(\d{2}))?\s*([ap])m$/i)
  if (!match) return null
  let hours = Number(match[1]) % 12
  if (match[3].toLowerCase() === 'p') hours += 12
  return `${String(hours).padStart(2, '0')}:${match[2] || '00'}:00`
}

const groupByFilm = (days) => {
  const films = new Map()
  for (const [date, day] of Object.entries(days)) {
    for (const movie of day.movies) {
      // One listing can be several films ("A + B" double bills)
      const titles = cleanTitle(movie.movie)
      for (const { title, year } of titles) {
        const key = title.toLowerCase()
        if (!films.has(key)) {
          films.set(key, {
            title,
            year: null,
            director: null,
            url: movie.url,
            programmeTypes: new Set(),
            showtimes: [],
          })
        }
        const film = films.get(key)
        film.year = film.year || year
        // A double bill's director field can't be attributed to either film
        if (titles.length === 1) film.director = film.director || movie.director || null
        ;(movie.programme_types || []).forEach((type) => film.programmeTypes.add(type))

        const times = movie.showtimes.length ? movie.showtimes.map(parseTime) : [null]
        for (const showTime of times) {
          const seen = film.showtimes.some((s) => s.showDate === date && s.showTime === showTime)
          if (!seen) film.showtimes.push({ showDate: date, showTime })
        }
      }
    }
  }
  return [...films.values()]
}

const findOrCreateFilm = async ({ title, director, year }, transaction) => {
  const film = await Film.findOne({
    where: where(fn('lower', col('title')), title.toLowerCase()),
    transaction,
  })
  if (!film) return Film.create({ title, director, year }, { transaction })
  const updates = {}
  if (!film.director && director) updates.director = director
  if (!film.year && year) updates.year = year
  if (Object.keys(updates).length) await film.update(updates, { transaction })
  return film
}

// Runs after the imports, outside their transactions, so a TMDB failure
// can't roll back a theater's listings.
const fetchMissingTmdbData = async () => {
  // const films = await Film.findAll({ where: { score: null, posterUrl: null } })
  const films = await Film.findAll({ where: { runtime: null } })
  let matched = 0
  for (const film of films) {
    try {
      const match = await searchFilm(film.title, film.year)
      if (match) {
        await film.update(match)
        matched += 1
      }
    } catch (error) {
      console.log(`TMDB lookup failed for "${film.title}": ${error.message}`)
    }
  }
  console.log(`TMDB: matched ${matched} of ${films.length} films`)
}

const importTheater = async (name, days) => {
  await sequelize.transaction(async (transaction) => {
    const [theater] = await Theater.findOrCreate({ where: { name }, transaction })
    await Listing.destroy({ where: { theaterId: theater.id }, transaction })

    const films = groupByFilm(days)
    for (const data of films) {
      const film = await findOrCreateFilm(data, transaction)
      const listing = await Listing.create(
        {
          theaterId: theater.id,
          filmId: film.id,
          url: data.url,
          programmeTypes: [...data.programmeTypes],
        },
        { transaction }
      )
      await Showtime.bulkCreate(
        data.showtimes.map((showtime) => ({ ...showtime, listingId: listing.id })),
        { transaction }
      )
    }
    console.log(`${name}: ${films.length} films`)
  })
}

const main = async () => {
  const files = process.argv.slice(2)
  if (!files.length) {
    console.log('usage: node seed.js <scrape.json> [...]')
    process.exit(1)
  }

  await connectToDatabase()

  for (const file of files) {
    const theaters = JSON.parse(fs.readFileSync(file, 'utf8'))
    for (const [name, days] of Object.entries(theaters)) {
      await importTheater(name, days)
    }
  }
  await fetchMissingTmdbData()
  await sequelize.close()
}

main()
