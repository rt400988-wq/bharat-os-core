/** @type {import('tailwindcss').Config} */
export default {
  content: ['./frontend/index.html', './frontend/src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        ink: '#0b1117',
        panel: '#111b24',
        line: '#26333d',
        saffron: '#f5a524',
        signal: '#2dd4bf',
        mist: '#a5b4c0',
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        display: ['Space Grotesk', 'Inter', 'ui-sans-serif', 'sans-serif'],
      },
      boxShadow: {
        glow: '0 0 0 1px rgba(45,212,191,.18), 0 16px 50px rgba(0,0,0,.28)',
      },
    },
  },
  plugins: [],
}
