import Accordion from '@mui/material/Accordion';
import AccordionSummary from '@mui/material/AccordionSummary';
import AccordionDetails from '@mui/material/AccordionDetails';
import Typography from '@mui/material/Typography';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import { useState } from 'react';
import TheatersIcon from '@mui/icons-material/Theaters';

export const TheaterAccordion = ({theaters, filmsByTheater}) => {

  // console.log(theaters)
  // console.log(filmsByTheater)
  // const id = React.useId();
  return (
    theaters.map(theater => (
      <Accordion key={theater.id}     
      >
        <AccordionSummary
        sx={{
        bgcolor: theater.color,
        color: (theme) => theme.palette.getContrastText(theater.color),
        '& .MuiAccordionSummary-expandIconWrapper': { color: 'inherit' },
      }}
          expandIcon={<ExpandMoreIcon />}
          aria-controls={`${theater.id}-panel-content`}
          id={`${theater.id}-panel-header`}
        >
          <Typography component="span"> 
            <TheatersIcon fontSize="inherit" sx={{ color: theater.color, verticalAlign: '-0.125em'}}/> 
            {theater.name} ({filmsByTheater.get(theater.id).length})</Typography>
        </AccordionSummary>
        <AccordionDetails>
          {filmsByTheater.get(theater.id).map(film => (
            <Typography key={film.id}>{film.title}</Typography>
          ))}
        </AccordionDetails>
      </Accordion>
    ))
  );
}