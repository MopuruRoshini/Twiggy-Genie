/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        forest: '#064B3D',
        'dark-green': '#073D32',
        'fresh-green': '#15966B',
        cream: '#FFF9F0',
        'cream-dark': '#F5ECE0',
        'brand-orange': '#FF922E',
        charcoal: '#171D1A',
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', 'Inter', 'Manrope', 'system-ui', 'sans-serif'],
        display: ['"Plus Jakarta Sans"', 'Manrope', 'sans-serif'],
        script: ['Caveat', 'cursive'],
      },
      boxShadow: {
        soft: '0 8px 30px rgba(7, 61, 50, 0.08)',
        card: '0 4px 20px rgba(23, 29, 26, 0.06)',
        floating: '0 20px 50px rgba(7, 61, 50, 0.16)',
      },
    },
  },
  plugins: [],
};
