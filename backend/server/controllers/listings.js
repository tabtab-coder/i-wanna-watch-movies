const router = require('express').Router()

const { Listing, Theater, Film, Showtime } = require('../models')

const FIELDS = ['theaterId', 'filmId', 'url', 'programmeTypes']

router.get('/', async (req, res) => {
  const listings = await Listing.findAll({ include: [Theater, Film] })
  res.json(listings)
})

router.post('/', async (req, res) => {
  try {
    const listing = await Listing.create(req.body, { fields: FIELDS })
    res.json(listing)
  } catch(error) {
    return res.status(400).json({ error })
  }
})

const listingFinder = async (req, res, next) => {
  req.listing = await Listing.findByPk(req.params.id, {
    include: [Theater, Film, Showtime],
    order: [[Showtime, 'showDate', 'ASC'], [Showtime, 'showTime', 'ASC']],
  })
  if (!req.listing) {
    return res.status(404).end()
  }
  next()
}

router.get('/:id', listingFinder, async (req, res) => {
  res.json(req.listing)
})

router.put('/:id', listingFinder, async (req, res) => {
  try {
    await req.listing.update(req.body, { fields: FIELDS })
    res.json(req.listing)
  } catch(error) {
    return res.status(400).json({ error })
  }
})

router.delete('/:id', listingFinder, async (req, res) => {
  await req.listing.destroy()
  res.status(204).end()
})

module.exports = router
