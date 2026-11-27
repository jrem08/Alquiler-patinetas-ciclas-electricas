-- Programa: Backend Alquiler de Patinetas y Ciclas Eléctricas
-- Objetivo: Crear la tabla de auditoría de puntos de acopio.
-- Fecha: 2026-11-26
-- Ejecutar como administrador después de crear las tablas del proyecto.
USE bd_alquiler_electricos;

CREATE TABLE IF NOT EXISTS auditoria_puntos_acopio (
    id_auditoria BIGINT NOT NULL AUTO_INCREMENT,
    operacion ENUM('I', 'U', 'D') NOT NULL,
    id_punto INT NOT NULL,
    datosAnteriores JSON NULL,
    datosNuevos JSON NULL,
    usuario VARCHAR(100) NOT NULL,
    fechaEvento TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_auditoria),
    INDEX idx_auditoria_punto (id_punto),
    INDEX idx_auditoria_fecha (fechaEvento)
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci;
