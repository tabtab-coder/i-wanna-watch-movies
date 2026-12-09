import { Box, Card, CardMedia, CardContent, Typography, Tooltip, Chip } from '@mui/material'
import ThumbsUpDownIcon from '@mui/icons-material/ThumbsUpDown';

  const FilmCard = ({ film }) => {
    // console.log(film)
    return (
      <Card sx={{ position: 'relative' }}>
        <CardMedia
          component="img"
          image={film.posterUrl}
          alt={film.title}
          sx={{ aspectRatio: '2 / 3', objectFit: 'cover' }}
        />

        <Chip
          icon={<ThumbsUpDownIcon sx={{ color: 'gold !important' }} />}
          label={film.vote_count !== 0 ? Number(film.score).toFixed(1) : '-'}
          size="small"
          sx={{
            position: 'absolute',
            bottom: 8,
            right: 8,
            bgcolor: 'rgba(0,0,0,0.7)',
            color: 'white',
            fontWeight: 600,
          }}
        />


        <CardContent sx={{backgroundColor: 'orange'}}>
          <Box sx={{ height: '2.0em', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
          <Tooltip describeChild disableFocusListener     title={
            <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
              {film.title}
              <ThumbsUpDownIcon fontSize="inherit" sx={{ color: 'gold' }} />
              {film.vote_count !== 0 ? Number(film.score).toFixed(2) : '(no vote count)'}
            </span>
          }
            sx={{backgroundColor: 'green'}}
          >
            <Typography
              variant="subtitle1"
              sx={{
                display: '-webkit-box',
                WebkitLineClamp: 2,
                WebkitBoxOrient: 'vertical',
                overflow: 'hidden',
                overflowWrap: 'anywhere',
                lineHeight: 1.0,
                textAlign: 'center',
                color:'green'
              }}
            >
              {<>{film.title}</>}
            </Typography>
          </Tooltip>
          </Box>

        </CardContent>
      </Card>
    )}
  export default FilmCard