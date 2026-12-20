FROM node:18-alpine

WORKDIR /frontend

COPY frontend/ /frontend/

RUN npm install

CMD ["npm", "start"]
