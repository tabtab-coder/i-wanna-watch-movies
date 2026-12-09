const router = require('express').Router()

const { Showtime, Listing, Theater, Film } = require('../models')

const FIELDS = ['listingId', 'showDate', 'showTime']

// ?date=2026-10-21 narrows to one day
router.get('/', async (req, res) => {
  const where = req.query.date ? { showDate: req.query.date } : {}
  const showtimes = await Showtime.findAll({
    where,
    // join through listings so each showtime carries its theater and film
    include: { model: Listing, include: [Theater, Film] },
    order: [['showDate', 'ASC'], ['showTime', 'ASC']],
  })
  res.json(showtimes)
})

router.post('/', async (req, res) => {
  try {
    const showtime = await Showtime.create(req.body, { fields: FIELDS })
    res.json(showtime)
  } catch(error) {
    return res.status(400).json({ error })
  }
})

const showtimeFinder = async (req, res, next) => {
  req.showtime = await Showtime.findByPk(req.params.id)
  if (!req.showtime) {
    return res.status(404).end()
  }
  next()
}

router.get('/:id', showtimeFinder, async (req, res) => {
  res.json(req.showtime)
})

router.put('/:id', showtimeFinder, async (req, res) => {
  try {
    await req.showtime.update(req.body, { fields: FIELDS })
    res.json(req.showtime)
  } catch(error) {
    return res.status(400).json({ error })
  }
})

router.delete('/:id', showtimeFinder, async (req, res) => {
  await req.showtime.destroy()
  res.status(204).end()
})

module.exports = router
