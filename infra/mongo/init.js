for (const name of ['measurements', 'media', 'analysis']) {
  const target = db.getSiblingDB(name);
  target.createUser({user: name, pwd: process.env[name.toUpperCase() + '_DB_PASSWORD'], roles: [{role: 'readWrite', db: name}]});
}
