const { Model, DataTypes } = require('sequelize')
const { sequelize } = require('../util/db')

class Listing extends Model {}
Listing.init(
  {
    id: {
      type: DataTypes.INTEGER,
      primaryKey: true,
      autoIncrement: true,
    },
    // theaterId and filmId are added by the associations in models/index.js
    url: {
      type: DataTypes.TEXT,
    },
    programmeTypes: {
      type: DataTypes.ARRAY(DataTypes.TEXT),
      allowNull: false,
      defaultValue: [],
    },
    scrapedAt: {
      type: DataTypes.DATE,
      allowNull: false,
      defaultValue: DataTypes.NOW,
    },
  },
  {
    sequelize,
    underscored: true,
    timestamps: false,
    modelName: 'listing',
    indexes: [
      { unique: true, fields: ['theater_id', 'film_id'] },
      { using: 'GIN', fields: ['programme_types'] }, // fast 'New Releases' = ANY(programme_types)
    ],
  }
)

module.exports = Listing