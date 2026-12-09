import {useState} from 'react';

import Paper from '@mui/material/Paper';
import BottomNavigation from '@mui/material/BottomNavigation';
import BottomNavigationAction from '@mui/material/BottomNavigationAction';
import SearchIcon from '@mui/icons-material/Search';
import TextField from '@mui/material/TextField';


export const FilmSearchBar = ({query, setQuery}) => {

  const [searchValue, setSearchValue] = useState(null);

  const toggle = (name) => { 
    // console.log(name)
    if (searchValue == name){
      setSearchValue(null);
      setQuery('');
    } else{
      setSearchValue(name);
    }
  }

  return (
    <Paper sx={{ position: 'fixed', bottom: 0, left: 0, right: 0, zIndex: 'appBar' }} elevation={3}>
        {searchValue === "search" ? 
          <TextField fullWidth  value={query} size="small" margin="dense" id="outlined-basic" label="Search" variant="standard" onChange={(event) => {setQuery(event.target.value);}}/> 
          : 
          null}

        <BottomNavigation
          showLabels
          value={searchValue}
          sx={{
            backgroundColor: 'green',
            '& .MuiBottomNavigationAction-root': { color: 'white' },
            '& .MuiBottomNavigationAction-root.Mui-selected': { color: 'gold' },
          }}
          onChange={(event, newValue) => {
            setSearchValue(newValue);
          }}
        >
          <BottomNavigationAction label="Search" value="search" icon={<SearchIcon />} onClick={() => toggle('search') }/>
        </BottomNavigation>
    </Paper>
  );
}
