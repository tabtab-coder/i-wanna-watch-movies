// Loads scraper output into the database.
// Usage: node seed.js ../cinemas.json ../cineplex_movies.json
//
// Each theatre in a file is replaced wholesale: its old listings (and, via
// CASCADE, their showtimes) are deleted and the fresh scrape is inserted, so
// running this again after a new scrape is safe.
const fs = require('fs')
const { fn, col, where } = require('sequelize')

const { sequelize, connectToDatabase } = require('./util/db')
const { Theater, Film, Listing, Showtime } = require('./models')

// '7:15PM', '7:15 pm', '7pm' -> '19:15:00'; anything else ('TBA') -> null
const parseTime = (text) => {
  const match = text.trim().match(/^(\d{1,2})(?::(\d{2}))?\s*([ap])m$/i)
  if (!match) return null
  let hours = Number(match[1]) % 12
  if (match[3].toLowerCase() === 'p') hours += 12
  return `${String(hours).padStart(2, '0')}:${match[2] || '00'}:00`
}

// The scrape is organised theatre -> date -> movies, but the database is
// theatre -> film -> showtimes, so regroup every theatre by film title.
const groupByFilm = (days) => {
  const films = new Map()
  for (const [date, day] of Object.entries(days)) {
    for (const movie of day.movies) {
      const key = movie.movie.trim().toLowerCase()
      if (!films.has(key)) {
        films.set(key, {
          title: movie.movie.trim(),
          director: null,
          url: movie.url,
          programmeTypes: new Set(),
          showtimes: [],
        })
      }
      const film = films.get(key)
      film.director = film.director || movie.director || null
      ;(movie.programme_types || []).forEach((type) => film.programmeTypes.add(type))

      // No listed times still means it's on that day (exhibitions, "TBA")
      const times = movie.showtimes.length ? movie.showtimes.map(parseTime) : [null]
      for (const showTime of new Set(times)) {
        film.showtimes.push({ showDate: date, showTime })
      }
    }
  }
  return [...films.values()]
}

// Films are unique on lower(title), which findOrCreate can't express
const findOrCreateFilm = async ({ title, director }, transaction) => {
  const film = await Film.findOne({
    where: where(fn('lower', col('title')), title.toLowerCase()),
    transaction,
  })
  if (!film) return Film.create({ title, director }, { transaction })
  if (!film.director && director) {
    await film.update({ director }, { transaction })
  }
  return film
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
  await sequelize.close()
}

main()
