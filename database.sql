CREATE DATABASE  IF NOT EXISTS `enviomx` /*!40100 DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci */ /*!80016 DEFAULT ENCRYPTION='N' */;
USE `enviomx`;
-- MySQL dump 10.13  Distrib 8.0.46, for Win64 (x86_64)
--
-- Host: 127.0.0.1    Database: enviomx
-- ------------------------------------------------------
-- Server version	8.0.46

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `clientes`
--

DROP TABLE IF EXISTS `clientes`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `clientes` (
  `id_cliente` int NOT NULL AUTO_INCREMENT,
  `id_usuario` int NOT NULL,
  `direccion` varchar(200) DEFAULT NULL,
  `ciudad` varchar(100) DEFAULT NULL,
  `estado` varchar(100) DEFAULT NULL,
  `codigo_postal` varchar(10) DEFAULT NULL,
  `fecha_registro` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_cliente`),
  UNIQUE KEY `id_usuario` (`id_usuario`),
  CONSTRAINT `fk_clientes_usuario` FOREIGN KEY (`id_usuario`) REFERENCES `usuarios` (`id_usuario`)
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `clientes`
--

LOCK TABLES `clientes` WRITE;
/*!40000 ALTER TABLE `clientes` DISABLE KEYS */;
INSERT INTO `clientes` VALUES (1,1,'Calle de prueba 123, Centro','Durango','Durango','34000','2026-10-21 09:10:46'),(2,6,'Calle de prueba 123, Centro','Durango','Durango','34000','2026-11-30 07:15:55'),(3,8,'Calle de prueba 123, Centro','Durango','Durango','34000','2026-11-30 10:26:39');
/*!40000 ALTER TABLE `clientes` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `cotizaciones`
--

DROP TABLE IF EXISTS `cotizaciones`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `cotizaciones` (
  `id_cotizacion` int NOT NULL AUTO_INCREMENT,
  `folio` varchar(30) NOT NULL,
  `id_cliente` int NOT NULL,
  `id_servicio` int NOT NULL,
  `origen_direccion` varchar(200) NOT NULL,
  `origen_ciudad` varchar(100) NOT NULL,
  `origen_estado` varchar(100) NOT NULL,
  `origen_cp` varchar(10) NOT NULL,
  `destino_direccion` varchar(200) NOT NULL,
  `destino_ciudad` varchar(100) NOT NULL,
  `destino_estado` varchar(100) NOT NULL,
  `destino_cp` varchar(10) NOT NULL,
  `peso_kg` decimal(8,2) NOT NULL,
  `largo_cm` decimal(8,2) DEFAULT NULL,
  `ancho_cm` decimal(8,2) DEFAULT NULL,
  `alto_cm` decimal(8,2) DEFAULT NULL,
  `importe_estimado` decimal(10,2) NOT NULL DEFAULT '0.00',
  `estado` enum('solicitada','enviada','aceptada','rechazada','vencida') NOT NULL DEFAULT 'solicitada',
  `notas` varchar(500) DEFAULT NULL,
  `fecha_creacion` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `id_vendedor` int DEFAULT NULL,
  PRIMARY KEY (`id_cotizacion`),
  UNIQUE KEY `folio` (`folio`),
  KEY `fk_cotizaciones_cliente` (`id_cliente`),
  KEY `fk_cotizaciones_servicio` (`id_servicio`),
  KEY `fk_cotizaciones_vendedor` (`id_vendedor`),
  CONSTRAINT `fk_cotizaciones_cliente` FOREIGN KEY (`id_cliente`) REFERENCES `clientes` (`id_cliente`),
  CONSTRAINT `fk_cotizaciones_servicio` FOREIGN KEY (`id_servicio`) REFERENCES `servicios` (`id_servicio`),
  CONSTRAINT `fk_cotizaciones_vendedor` FOREIGN KEY (`id_vendedor`) REFERENCES `usuarios` (`id_usuario`) ON DELETE SET NULL
) ENGINE=InnoDB AUTO_INCREMENT=5 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `cotizaciones`
--

LOCK TABLES `cotizaciones` WRITE;
/*!40000 ALTER TABLE `cotizaciones` DISABLE KEYS */;
INSERT INTO `cotizaciones` VALUES (1,'COT-95AD4B7BCF',1,1,'Calle de prueba 123, Centro','Durango','Durango','34000','Avenida de prueba 456, Centro','Ciudad de México','Ciudad de México','06000',2.00,20.00,15.00,10.00,175.00,'solicitada',NULL,'2026-10-21 09:10:46',4),(2,'COT-EFE4D3F9BF',2,1,'Calle de prueba 123, Centro','Durango','Durango','34000','Avenida de prueba 456, Centro','Ciudad de México','Ciudad de México','06000',3.00,50.00,30.00,30.00,175.00,'solicitada',NULL,'2026-11-30 07:15:55',NULL),(3,'COT-2EE2505B8D',2,3,'Calle de prueba 123, Centro','Durango','Durango','34000','Avenida de prueba 456, Centro','Ciudad de México','Ciudad de México','06000',5.00,30.00,30.00,30.00,400.00,'solicitada',NULL,'2026-11-30 07:19:04',NULL),(4,'COT-D31DEDB51F',3,2,'Calle de prueba 123, Centro','Durango','Durango','34000','Avenida de prueba 456, Centro','Ciudad de México','Ciudad de México','06000',70.00,50.00,30.00,100.00,250.00,'solicitada',NULL,'2026-11-30 10:26:39',NULL);
/*!40000 ALTER TABLE `cotizaciones` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `historial_estados_cotizacion`
--

DROP TABLE IF EXISTS `historial_estados_cotizacion`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `historial_estados_cotizacion` (
  `id_historial` int NOT NULL AUTO_INCREMENT,
  `id_cotizacion` int NOT NULL,
  `id_usuario` int NOT NULL,
  `estado_anterior` enum('solicitada','enviada','aceptada','rechazada','vencida') NOT NULL,
  `estado_nuevo` enum('solicitada','enviada','aceptada','rechazada','vencida') NOT NULL,
  `fecha_cambio` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_historial`),
  KEY `fk_historial_cotizacion` (`id_cotizacion`),
  KEY `fk_historial_usuario` (`id_usuario`),
  CONSTRAINT `fk_historial_cotizacion` FOREIGN KEY (`id_cotizacion`) REFERENCES `cotizaciones` (`id_cotizacion`) ON DELETE CASCADE,
  CONSTRAINT `fk_historial_usuario` FOREIGN KEY (`id_usuario`) REFERENCES `usuarios` (`id_usuario`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `historial_estados_cotizacion`
--

LOCK TABLES `historial_estados_cotizacion` WRITE;
/*!40000 ALTER TABLE `historial_estados_cotizacion` DISABLE KEYS */;
/*!40000 ALTER TABLE `historial_estados_cotizacion` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `roles`
--

DROP TABLE IF EXISTS `roles`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `roles` (
  `id_rol` int NOT NULL AUTO_INCREMENT,
  `nombre_rol` varchar(40) NOT NULL,
  `descripcion` varchar(200) DEFAULT NULL,
  PRIMARY KEY (`id_rol`),
  UNIQUE KEY `nombre_rol` (`nombre_rol`)
) ENGINE=InnoDB AUTO_INCREMENT=6 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `roles`
--

LOCK TABLES `roles` WRITE;
/*!40000 ALTER TABLE `roles` DISABLE KEYS */;
INSERT INTO `roles` VALUES (1,'cliente','Consulta y contrata servicios de envío'),(2,'vendedor_especialista','Gestiona y documenta los servicios'),(3,'analista','Consulta estadísticas e historial'),(4,'gerente','Supervisa las operaciones'),(5,'administrador','Administra usuarios y configuración');
/*!40000 ALTER TABLE `roles` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `servicios`
--

DROP TABLE IF EXISTS `servicios`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `servicios` (
  `id_servicio` int NOT NULL AUTO_INCREMENT,
  `nombre` varchar(80) NOT NULL,
  `descripcion` varchar(300) DEFAULT NULL,
  `tiempo_estimado_dias` smallint unsigned DEFAULT NULL,
  `precio_base` decimal(10,2) NOT NULL,
  `activo` tinyint(1) NOT NULL DEFAULT '1',
  PRIMARY KEY (`id_servicio`),
  UNIQUE KEY `nombre` (`nombre`)
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `servicios`
--

LOCK TABLES `servicios` WRITE;
/*!40000 ALTER TABLE `servicios` DISABLE KEYS */;
INSERT INTO `servicios` VALUES (1,'Envío estándar','Servicio nacional de envío regular',5,175.00,1),(2,'Envío exprés','Servicio nacional de envío prioritario',2,250.00,1),(3,'Envíos empresariales','Modalidad de referencia para clientes empresariales',4,400.00,1);
/*!40000 ALTER TABLE `servicios` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `usuarios`
--

DROP TABLE IF EXISTS `usuarios`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `usuarios` (
  `id_usuario` int NOT NULL AUTO_INCREMENT,
  `id_rol` int NOT NULL,
  `nombre_completo` varchar(120) NOT NULL,
  `correo` varchar(150) NOT NULL,
  `telefono` varchar(20) DEFAULT NULL,
  `password_hash` varchar(255) DEFAULT NULL,
  `estado_cuenta` enum('pendiente','activa','bloqueada') NOT NULL DEFAULT 'pendiente',
  `fecha_creacion` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_usuario`),
  UNIQUE KEY `correo` (`correo`),
  KEY `fk_usuarios_rol` (`id_rol`),
  CONSTRAINT `fk_usuarios_rol` FOREIGN KEY (`id_rol`) REFERENCES `roles` (`id_rol`)
) ENGINE=InnoDB AUTO_INCREMENT=9 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `usuarios`
--

LOCK TABLES `usuarios` WRITE;
/*!40000 ALTER TABLE `usuarios` DISABLE KEYS */;
INSERT INTO `usuarios` VALUES (1,1,'Cliente Prueba','cliente.prueba@example.com','6180000000','123456789qwe','activa','2026-10-21 09:10:46'),(2,5,'Jason','jasonprueba1@gmail.com','6750000000','scrypt:32768:8:1$6yFThIxOgIKiFpUd$e8013758fb378f68015bc9237d6d4e0fa984f18762ccad2213a4bca83080007a0b2fb6115e8d631242e0c0c332fdcc70705d3911646fbe7311c7842775862da1','activa','2026-10-21 09:58:33'),(3,1,'Cliente de Prueba','cliente.prueba@enviomx.com','6181234567','scrypt:32768:8:1$3SDqpEmdbggwvcYR$4687c1f5142dbc673fc911ee5a41e96db970639c0a159f2dc46b4c1f5bf1f07e9809d2a153b38cc7663c7ca5e31f6a43d20f647d6aa50c679a528ad0e64e49ad','activa','2026-11-07 00:51:12'),(4,2,'Vendedor de Prueba','vendedor.prueba@enviomx.com','6187654321','scrypt:32768:8:1$xik2NnRj2jcboPjf$123451b6fcd6a0842e213e90c2d24a8b09953573c718a337accf3a622db02044442268a998268df53087639db40c0f118037ec3c0dddc412a7a411f4604d4b34','activa','2026-11-07 00:51:12'),(6,1,'Cliente de Prueba Jason','jasonprueba1enviomx@gmail.com','6751011010','scrypt:32768:8:1$lA6F04gp0lgKA2my$4bd127937926203dd53f63dff30ff28a9d232d5b6ad7662320177177097d616bdfa610309ac266e1d06b1c8be9cade87ccad1f48df8d642004d759a966df52b9','activa','2026-11-30 07:11:59'),(7,2,'Vendedor de Prueba Jason','jasonpruebavendedor1enviomx@gmail.com','6181010101','scrypt:32768:8:1$gUR52MMuVevqPaCH$516055cd2cc7afc58606bf7abb9b497490322b0cd48824fa8a147f25d9493d69a4369247b856c49cca28f693fd0bd0c6c0de76ddad479153be01acaa638d7096','activa','2026-11-30 07:11:59'),(8,1,'Marisol R','newsites69@gmail.com','6180000000','scrypt:32768:8:1$GD6Fi1zIWbA0tu9P$231b246b3ab5a8b6e8bd73d252e61fc42102aa6df53f1eb0baa4675b01ce2e4a9b5bd33c71fd14e1749be216e9caef1dc6aa31a4a00555e11936ccc88fbfb9bf','activa','2026-11-30 10:26:39');
/*!40000 ALTER TABLE `usuarios` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Dumping events for database 'enviomx'
--

--
-- Dumping routines for database 'enviomx'
--
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-12-01 13:12:53
