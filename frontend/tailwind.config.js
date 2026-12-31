/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        // GigKavach Brand Colors
        gigkavach: {
          'navy': '#0A1A30',           // Primary brand - backgrounds, sidebar
          'navy-light': '#162236',     // Lighter navy for gradients
          'orange': '#FF7A3D',         // Accent - CTAs, urgency, alerts
          'green': '#22C55E',          // Safe green - paid, low risk
          'amber': '#F59E0B',          // Warning amber - pending, medium risk
          'red': '#EF4444',            // Danger red - fraud, catastrophic
          'surface': '#10263F',        // Card surfaces on dark bg
          'go': '#16BE85',             // The one colour for actions, as in the story and the bot
          'ink': '#04231A',            // Text on it
          'focus': '#D9731A',
          'slate': '#1F2937',          // Secondary surface
        },
        // Greys mixed with the navy of the night sky, so panels and text belong to it.
        gray: { 50: '#F3F8FA', 100: '#E6EEF2', 200: '#D5E0E7', 300: '#B9C9D4', 400: '#8FA6B7', 500: '#557085', 600: '#3B5670', 700: '#24405F', 800: '#17324F', 900: '#0C2540' },
      },
      fontFamily: {
        display: ['"Anek Latin"', 'system-ui', 'sans-serif'],
        body: ['"Anek Latin"', 'system-ui', 'sans-serif'],
        mono: ['"Anek Latin"', 'ui-monospace', 'monospace'],
      },
      animation: {
        'pulse-fast': 'pulse 1.5s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        'glow': 'glow 2s ease-in-out infinite',
      },
      keyframes: {
        glow: {
          '0%, 100%': { opacity: '1' },
          '50%': { opacity: '0.7' },
        },
      },
      boxShadow: {
        'card': '0 1px 3px rgba(0, 0, 0, 0.08), 0 1px 2px rgba(0, 0, 0, 0.04)',
        'card-hover': '0 4px 6px rgba(0, 0, 0, 0.12), 0 2px 4px rgba(0, 0, 0, 0.06)',
      },
    },
  },
  plugins: [],
};
