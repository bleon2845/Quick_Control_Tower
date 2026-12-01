# Quick Control Tower Web — Next.js frontend
FROM node:20-alpine AS deps
WORKDIR /app
COPY web/package.json web/package-lock.json* ./
RUN npm ci 2>/dev/null || npm install

FROM node:20-alpine AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY web/ .
# Browser may still see NEXT_PUBLIC_API_URL; server rewrites must reach the API
# service on the Compose network (not localhost inside the web container).
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ARG API_BACKEND_URL=http://api:8000
ARG NEXT_PUBLIC_FINANCE_API_MODE=snapshot
ARG NEXT_PUBLIC_KPI_API_MODE=snapshot
ARG NEXT_PUBLIC_GA_MEASUREMENT_ID=
ARG NEXT_PUBLIC_PRIVACY_URL=
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
ENV API_BACKEND_URL=$API_BACKEND_URL
ENV NEXT_PUBLIC_FINANCE_API_MODE=$NEXT_PUBLIC_FINANCE_API_MODE
ENV NEXT_PUBLIC_KPI_API_MODE=$NEXT_PUBLIC_KPI_API_MODE
ENV NEXT_PUBLIC_GA_MEASUREMENT_ID=$NEXT_PUBLIC_GA_MEASUREMENT_ID
ENV NEXT_PUBLIC_PRIVACY_URL=$NEXT_PUBLIC_PRIVACY_URL
ENV DOCKER_BUILD=1
RUN npm run build

FROM node:20-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production
RUN addgroup --system --gid 1001 nodejs && adduser --system --uid 1001 nextjs
COPY --from=builder /app/public ./public
COPY --from=builder --chown=nextjs:nodejs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/.next/static ./.next/static
USER nextjs
EXPOSE 3000
ENV PORT=3000
ENV HOSTNAME=0.0.0.0
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD node -e "require('http').get('http://127.0.0.1:3000/',(r)=>process.exit(r.statusCode&&r.statusCode<500?0:1)).on('error',()=>process.exit(1))"
CMD ["node", "server.js"]
