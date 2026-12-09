const router = require('express').Router()

const { Theater, Listing, Film } = require('../models')

router.get('/', async (req, res) => {
  const theaters = await Theater.findAll({ order: [['name', 'ASC']] })
  res.json(theaters)
})

router.post('/', async (req, res) => {
  try {
    const theater = await Theater.create(req.body, { fields: ['name', 'url', 'color'] })
    res.json(theater)
  } catch(error) {
    return res.status(400).json({ error })
  }
})

const theaterFinder = async (req, res, next) => {
  req.theater = await Theater.findByPk(req.params.id, {
    include: { model: Listing, include: Film },
  })
  if (!req.theater) {
    return res.status(404).end()
  }
  next()
}

router.get('/:id', theaterFinder, async (req, res) => {
  res.json(req.theater)
})

router.put('/:id', theaterFinder, async (req, res) => {
  try {
    await req.theater.update(req.body, { fields: ['name', 'url', 'color'] })
    res.json(req.theater)
  } catch(error) {
    return res.status(400).json({ error })
  }
})

router.delete('/:id', theaterFinder, async (req, res) => {
  await req.theater.destroy()
  res.status(204).end()
})

module.exports = router
