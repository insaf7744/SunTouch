SELECT c.id, c.name, c.phone, c.photo, l.b, l.label
-- Каждая пара хранится один раз, с меньшим id в a.
-- LEFT JOIN оставит в выдаче и людей без исходящих строк.
FROM contacts AS c
LEFT JOIN links AS l ON l.a = c.id
ORDER BY c.id, l.b
