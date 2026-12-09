const { Model, DataTypes, Op } = require('sequelize')
const { sequelize } = require('../util/db')

class Showtime extends Model {}
Showtime.init(
  {
    id: {
      type: DataTypes.INTEGER,
      primaryKey: true,
      autoIncrement: true,
    },
    // listingId is added by the association in models/index.js
    showDate: {
      type: DataTypes.DATEONLY, // '2026-10-21'
      allowNull: false,
    },
    showTime: {
      type: DataTypes.TIME, // '19:15:00'; NULL = on that day, no set time (exhibitions, "TBA")
    },
  },
  {
    sequelize,
    underscored: true,
    timestamps: false,
    modelName: 'showtime',
    indexes: [
      { fields: ['show_date', 'show_time'] },
      // No duplicate screenings. Two partial indexes so NULL times are also
      // kept unique (works on every Postgres version, unlike NULLS NOT DISTINCT).
      {
        name: 'showtimes_unique_timed',
        unique: true,
        fields: ['listing_id', 'show_date', 'show_time'],
        where: { show_time: { [Op.ne]: null } },
      },
      {
        name: 'showtimes_unique_untimed',
        unique: true,
        fields: ['listing_id', 'show_date'],
        where: { show_time: null },
      },
    ],
  }
)

module.exports = Showtime