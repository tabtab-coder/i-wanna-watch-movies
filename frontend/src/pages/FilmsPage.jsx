import {useShowtimes} from '../context/ShowtimesContext'
import FilmCard from '../components/FilmCards';
import { Grid } from '@mui/material';
import {useState} from 'react';

import {FilmSearchBar} from '../components/FilmSearchBar'; 


export const FilmsPage = () => {

  const [query, setQuery] = useState('');
  const { showtimes, loading, error } = useShowtimes();

  if (error) return <p>Couldn't load Films</p>
  if (loading) return <p>Loading…</p>

  const noPoster = [...new Map(showtimes.filter(s => s.film.posterUrl === null).map(s => [s.film.id, s.film, s.theater])).values()]
  const withPoster = [...new Map(showtimes.filter(s => s.film.posterUrl !== null).map(s => [s.film.id, s.film, s.theater])).values()]
  
  // const films = [...new Map(showtimes.map(s => [s.film.id, s.film])).values()]

  const q = query.trim().toLowerCase();
  const visibleFilms = q
    ? withPoster.filter(film => film.title.toLowerCase().includes(q))
    : withPoster;


  return (
    <Grid container spacing={2} sx={{ pb: 10 }}>
      {visibleFilms.map(film => (
        <Grid key={film.id} size={{ xs: 6, sm: 4, md: 3, lg: 2 }}>
          <FilmCard film={film} />
        </Grid>
      ))}
      <FilmSearchBar query={query} setQuery={setQuery}/>
    </Grid>
  )
}