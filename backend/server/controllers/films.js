const router = require('express').Router()

const { Film, Listing, Theater } = require('../models')

router.get('/', async (req, res) => {
  const films = await Film.findAll(
    {
       order: [['title', 'ASC']],
      //   include: [
      //   {
      //     model: Listing,
      //     through: { attributes: [theaterId] }, // Hide unwanted `PlayerGameTeam` nested object from results
      //   },
      // ]

    include: {
      model: Listing,
      attributes: ['url'],
      include: { model: Theater, attributes: ['name'] },
    }, 
    }
  )
  res.json(films)
})

// router.get('/', async (req, res) => {
//   const films = await Film.findAll({ order: [['title', 'ASC']] })
//   res.json(films)
// })

router.post('/', async (req, res) => {
  try {
    const film = await Film.create(req.body, { fields: ['title', 'director'] })
    res.json(film)
  } catch(error) {
    return res.status(400).json({ error })
  }
})

const filmFinder = async (req, res, next) => {
  req.film = await Film.findByPk(req.params.id, {
    include: { model: Listing, include: Theater },
  })
  if (!req.film) {
    return res.status(404).end()
  }
  next()
}

// film by theater
// router.get('/', async () => {

// })

// film by time range?



const tmdb = require('../util/tmdb')

// Looks up a film on TMDB
router.get('/:id/tmdb', filmFinder, async (req, res) => {
  const match = await tmdb.searchFilm(req.film.title, req.film.year)
  if (!match) return res.status(404).json({ error: 'no TMDB match' })
  await req.film.update(match)
  res.json(req.film)
})

router.get('/:id', filmFinder, async (req, res) => {
  res.json(req.film)
})

router.put('/:id', filmFinder, async (req, res) => {
  try {
    await req.film.update(req.body, { fields: ['title', 'director'] })
    res.json(req.film)
  } catch(error) {
    return res.status(400).json({ error })
  }
})

// Fails with 400 while any theatre still lists the film (onDelete: RESTRICT)
router.delete('/:id', filmFinder, async (req, res) => {
  try {
    await req.film.destroy()
    res.status(204).end()
  } catch(error) {
    return res.status(400).json({ error })
  }
})

module.exports = router
