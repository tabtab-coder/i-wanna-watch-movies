const { DataTypes } = require('sequelize')

const columns = {
  popularity: { type: DataTypes.FLOAT },
  runtime: { type: DataTypes.INTEGER },
  tmdb_id: { type: DataTypes.INTEGER },
}

module.exports = {
  up: async ({ context: queryInterface }) => {
    const existing = await queryInterface.describeTable('films')
    for (const [name, definition] of Object.entries(columns)) {
      if (!existing[name]) await queryInterface.addColumn('films', name, definition)
    }
  },
  down: async ({ context: queryInterface }) => {
    for (const name of Object.keys(columns)) {
      await queryInterface.removeColumn('films', name)
    }
  },
}
