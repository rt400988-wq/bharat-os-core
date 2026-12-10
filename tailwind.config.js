/** @type {import('tailwindcss').Config} */
export default {
  content: ['./frontend/index.html', './frontend/src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        ink: '#F8FAFC',
        panel: '#FFFFFF',
        line: '#CBD5E1',
        navy: '#0F294A',
        krishi: '#15803D',
        saffron: '#CA8A04',
        mist: '#64748B',
      },
      fontFamily: {
        sans: ['Inter', 'Noto Sans Devanagari', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        display: ['Inter', 'Noto Sans Devanagari', 'ui-sans-serif', 'sans-serif'],
      },
      boxShadow: {
        glow: '0 4px 16px rgba(15,41,74,.04)',
      },
    },
  },
  plugins: [],
}
