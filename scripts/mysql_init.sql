CREATE DATABASE IF NOT EXISTS graphrag;
USE graphrag;

CREATE TABLE IF NOT EXISTS persons (
    id          VARCHAR(64)  PRIMARY KEY,
    name        VARCHAR(255) NOT NULL,
    title       VARCHAR(255),
    bio         TEXT,
    created_at  TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_name (name)
);

CREATE TABLE IF NOT EXISTS companies (
    id          VARCHAR(64)  PRIMARY KEY,
    name        VARCHAR(255) NOT NULL,
    industry    VARCHAR(255),
    description TEXT,
    created_at  TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_name (name)
);

CREATE TABLE IF NOT EXISTS person_company (
    id          INT          AUTO_INCREMENT PRIMARY KEY,
    person_id   VARCHAR(64)  NOT NULL,
    company_id  VARCHAR(64)  NOT NULL,
    role        VARCHAR(255),
    since_year  INT,
    FOREIGN KEY (person_id)  REFERENCES persons(id)   ON DELETE CASCADE,
    FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE,
    UNIQUE KEY uq_person_company (person_id, company_id, role)
);

CREATE TABLE IF NOT EXISTS relationships (
    id                  INT          AUTO_INCREMENT PRIMARY KEY,
    person1_id          VARCHAR(64)  NOT NULL,
    person2_id          VARCHAR(64)  NOT NULL,
    relationship_type   VARCHAR(128) NOT NULL,
    context             TEXT,
    source_url          VARCHAR(1024),
    confidence          FLOAT        DEFAULT 1.0,
    created_at          TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (person1_id) REFERENCES persons(id) ON DELETE CASCADE,
    FOREIGN KEY (person2_id) REFERENCES persons(id) ON DELETE CASCADE,
    INDEX idx_person1 (person1_id),
    INDEX idx_person2 (person2_id),
    INDEX idx_type    (relationship_type)
);

CREATE TABLE IF NOT EXISTS articles (
    id          VARCHAR(64)  PRIMARY KEY,
    url         VARCHAR(1024) NOT NULL,
    title       VARCHAR(512),
    content     MEDIUMTEXT,
    fetched_at  TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_url (url(191))
);

CREATE TABLE IF NOT EXISTS article_mentions (
    id          INT          AUTO_INCREMENT PRIMARY KEY,
    article_id  VARCHAR(64)  NOT NULL,
    person_id   VARCHAR(64)  NOT NULL,
    FOREIGN KEY (article_id) REFERENCES articles(id) ON DELETE CASCADE,
    FOREIGN KEY (person_id)  REFERENCES persons(id)  ON DELETE CASCADE,
    UNIQUE KEY uq_article_person (article_id, person_id)
);
