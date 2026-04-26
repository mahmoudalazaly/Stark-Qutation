/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50:  "#eff7fc",
          100: "#d6ebf7",
          200: "#addff0",
          300: "#84d1e7",
          400: "#4cb9db",
          500: "#1f9dc7",
          600: "#167ea5",
          700: "#0f5f80",
          800: "#0b455d",
          900: "#082c3d",
        },
      },
    },
  },
  plugins: [],
}
