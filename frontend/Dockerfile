# Tahap 1: Build aplikasi React/JS
FROM node:20-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

# Tahap 2: Jalankan hasil build dengan Nginx
FROM nginx:alpine
# Catatan: Ganti /app/dist menjadi /app/build jika memakai Create React App (CRA)
COPY --from=builder /app/dist /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]