FROM node:22-alpine AS build
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npx nuxt build

FROM node:22-alpine
ENV NODE_ENV=production PORT=3100 HOST=0.0.0.0
WORKDIR /web
COPY --from=build /web/.output ./.output
USER node
EXPOSE 3100
CMD ["node", ".output/server/index.mjs"]
