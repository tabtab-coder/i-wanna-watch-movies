import { NavLink, Outlet } from 'react-router'

import { AppBar, Toolbar, IconButton, Box, Button, Menu, MenuItem, Typography, CssBaseline } from '@mui/material';
import { createTheme, ThemeProvider } from '@mui/material/styles';

const theme = createTheme({
  palette: {
    primary: { main: '#1a1a2e' },
    secondary: { main: '#e94560' },
  },
});

const links = [
  {to: '/', label: 'Calendar'}, 
  {to: 'films', label: 'Films'}, 
  {to: 'theaters', label: 'Theaters'},
  // {to: 'import', label: 'Import'}
]


const Layout = () => (
  <ThemeProvider theme={theme}>
    <CssBaseline />
    <AppBar position="static" elevation={0} className="vhs-screen vhs-nav">
        <Box sx={{ flexGrow: 1, display: { xs: 'flex', md: 'flex' }, justifyContent: 'center' }}>
          {links.map(({to, label}) => (
            <Button
              key={to}
              to={to}
              component={NavLink}
              className="vhs-text"
              sx={{ my: 2, mx: 1, fontSize: '1.5rem', display: 'block', '&.active': { backgroundColor: 'rgba(255,255,255,0.15)' } }}
            >
              {label}
            </Button>
          ))}
        </Box>
    </AppBar>

    <main>
      <Outlet />
    </main>
  </ThemeProvider>
)

export default Layout