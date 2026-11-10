const { DataTypes } = require('sequelize')

// [latitude, longitude], keyed by the names the scrapers use
const positions = {
  'Revue Cinema': [43.65124336639971, -79.45104597347124],
  'Fox Theatre': [43.67297133217331, -79.28728944463488],
  'Imagine Cinemas Carlton': [43.661522671105, -79.3815251581288],
  'Paradise Theatre': [43.66129928008207, -79.43073963114203],
  'Hot Docs Ted Rogers Cinema': [43.66558846416894, -79.41047540677636],
  'Cineplex Cinemas Yonge-Dundas and VIP': [43.65710370066342, -79.38035098696454],
  'Scotiabank Theatre Toronto': [43.64898944087514, -79.3911660292939],
  'TIFF Bell Lightbox': [43.64661574316246, -79.39034925730608],
}

module.exports = {
  up: async ({ context: queryInterface }) => {
    const existing = await queryInterface.describeTable('theaters')
    if (!existing.position) {
      await queryInterface.addColumn('theaters', 'position', {
        type: DataTypes.ARRAY(DataTypes.FLOAT),
      })
    }

    // Upsert so theaters that haven't been seeded yet still get a position;
    // seed.js finds theaters by name, so it will reuse these rows.
    for (const [name, [lat, lng]] of Object.entries(positions)) {
      await queryInterface.sequelize.query(
        `INSERT INTO theaters (name, "position")
         VALUES (:name, ARRAY[:lat, :lng]::double precision[])
         ON CONFLICT (name) DO UPDATE SET "position" = EXCLUDED."position"`,
        { replacements: { name, lat, lng } }
      )
    }
  },
  down: async ({ context: queryInterface }) => {
    await queryInterface.removeColumn('theaters', 'position')
  },
}
