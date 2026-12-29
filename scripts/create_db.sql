-- psql -U postgres -f scripts\create_db.sql   (change the password, and use the same one in .env)
CREATE USER airstream PASSWORD 'Asmita@2005';
CREATE DATABASE airstream OWNER airstream;
CREATE DATABASE airstream_test OWNER airstream;
