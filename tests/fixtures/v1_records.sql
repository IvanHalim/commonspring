-- Fictional records for the original, unmodified schema.sql (user_version 1).
INSERT INTO users VALUES ('s','Steward','s@example.test','disabled',10),('a','Applicant','a@example.test','disabled',11),('b','Neighbor','b@example.test','disabled',12),('z','Former','z@example.test','disabled',13);
INSERT INTO circles VALUES ('v1','Original circle','A fictional legacy circle',100,100,700,50,75,48,20,20);
INSERT INTO memberships VALUES ('v1','s','steward',1,20,20),('v1','a','member',1,30,30),('v1','b','member',1,40,40),('v1','z','member',0,45,45);
INSERT INTO requests(id,circle_id,applicant_id,title,category,summary,private_details,amount,status,created_at,closes_at,quorum_pct,approval_pct,reserve_floor)
VALUES ('reserved','v1','a','Transport','Other','Public summary','Legacy private evidence',300,'approved',50,90,50,75,100),
('pending','v1','b','Food','Other','Public essentials','',200,'voting',55,9999999999,50,75,100),
('paid','v1','a','Earlier support','Other','Earlier summary','',80,'paid',35,43,50,75,100),
('corrected','v1','b','Earlier correction','Other','Earlier summary','',60,'reversed',41,49,50,75,100);
INSERT INTO eligible_voters VALUES ('pending','s',0),('pending','a',0),('pending','z',1),('reserved','s',0),('reserved','b',0);
INSERT INTO votes VALUES ('pending','z','abstain',56),('reserved','s','yes',51),('reserved','b','yes',52);
INSERT INTO ledger VALUES ('in','v1','s','s',NULL,'contribution',1000,'opening',NULL,'',34),
('out','v1','s','a','paid','payout',-80,'payout-paid',NULL,'',44),
('out2','v1','s','b','corrected','payout',-60,'payout-corrected',NULL,'',47),
('fix','v1','s','b','corrected','reversal',60,'reversal-out2','out2','Private historical reason',48);
INSERT INTO comments VALUES ('note','reserved','a','Private legacy comment','private',51);
INSERT INTO audit_events VALUES ('audit','v1','s','circle.created','v1','{}',20);
