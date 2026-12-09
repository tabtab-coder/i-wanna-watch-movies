const Theater = require('./theater')
const Film = require('./film')
const Listing = require('./listing')
const Showtime = require('./showtime')

// Deleting a theatre removes its listings, and deleting a listing removes its
// showtimes — so a re-scrape is just: Listing.destroy({ where: { theaterId } })
Theater.hasMany(Listing, { foreignKey: { allowNull: false }, onDelete: 'CASCADE' })
Listing.belongsTo(Theater)

// Films are shared between theatres, so a film can't be deleted while listed.
Film.hasMany(Listing, { foreignKey: { allowNull: false }, onDelete: 'RESTRICT' })
Listing.belongsTo(Film)

Listing.hasMany(Showtime, { foreignKey: { allowNull: false }, onDelete: 'CASCADE' })
Showtime.belongsTo(Listing)

module.exports = { Theater, Film, Listing, Showtime }
