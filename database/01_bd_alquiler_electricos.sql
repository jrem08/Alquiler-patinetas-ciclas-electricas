-- =====================================================
-- PROYECTO: Alquiler de Patinetas y Ciclas Eléctricas
-- PAT-0003 - CRUD Puntos de Acopio con FK a Zonas
-- Script 1: crear la base de datos y las tablas
-- Ejecutar en MySQL Workbench con un usuario administrador (root)
-- Se puede ejecutar varias veces sin errores.
-- =====================================================
CREATE DATABASE IF NOT EXISTS bd_alquiler_electricos
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE bd_alquiler_electricos;

CREATE TABLE IF NOT EXISTS zonas (
    id_zona           INT AUTO_INCREMENT PRIMARY KEY,
    nombre            VARCHAR(100)  NOT NULL UNIQUE,
    latitud           DECIMAL(10,7) NOT NULL,
    longitud          DECIMAL(10,7) NOT NULL,
    radio_cobertura_m FLOAT         NOT NULL,
    CONSTRAINT chk_zona_latitud  CHECK (latitud BETWEEN -90 AND 90),
    CONSTRAINT chk_zona_longitud CHECK (longitud BETWEEN -180 AND 180),
    CONSTRAINT chk_zona_radio    CHECK (radio_cobertura_m > 0)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS puntos_acopio (
    id_punto         INT AUTO_INCREMENT PRIMARY KEY,
    id_zona          INT           NOT NULL,
    nombre           VARCHAR(100)  NOT NULL,
    direccion        VARCHAR(200)  NOT NULL,
    latitud          DECIMAL(10,7) NOT NULL,
    longitud         DECIMAL(10,7) NOT NULL,
    capacidad_maxima INT           NOT NULL,
    fecha_creacion   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_punto_zona FOREIGN KEY (id_zona)
        REFERENCES zonas(id_zona)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT chk_punto_latitud   CHECK (latitud BETWEEN -90 AND 90),
    CONSTRAINT chk_punto_longitud  CHECK (longitud BETWEEN -180 AND 180),
    CONSTRAINT chk_punto_capacidad CHECK (capacidad_maxima > 0)
) ENGINE=InnoDB;

INSERT INTO zonas (nombre, latitud, longitud, radio_cobertura_m) VALUES
    ('Zona Centro', 4.8133000, -75.6961000, 1500),
    ('Zona Norte',  4.8300000, -75.6900000, 2000),
    ('Zona Sur',    4.7900000, -75.7000000, 1800)
ON DUPLICATE KEY UPDATE nombre = VALUES(nombre);
