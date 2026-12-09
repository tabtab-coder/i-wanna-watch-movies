const { DataTypes } = require('sequelize')

const columns = {
  score: { type: DataTypes.FLOAT },
  poster_url: { type: DataTypes.TEXT },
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
