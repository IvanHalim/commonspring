-- Closed schema-4 history. Old rights and ownerless funds must remain what they were.
INSERT INTO terms VALUES ('first','v1',1,100,200,110,1000,110,1000,'ended','shared',0,0,0,500,
 0,0,0,14,48,50,75,48,6,'["Old communal gift"]',0);
INSERT INTO participants VALUES ('first','b',110,NULL,NULL,0);
INSERT INTO veto_evaluations VALUES ('first','b',110,1000,'earned',1000);
INSERT INTO tokens VALUES ('prior','b','first',1000,'consumed',1400,NULL,0);
INSERT INTO tokens VALUES ('unused','a','first',1000,'available',NULL,NULL,0);
INSERT INTO terms VALUES ('old','v1',2,1100,1200,0,2000,NULL,NULL,'draft','shared',0,0,0,500,
 1,0,0,14,48,50,75,48,6,'["Old communal gift and veto"]',1);
INSERT INTO commitments VALUES ('old','b','prior','consumed','old-need');
INSERT INTO term_snapshots VALUES ('old',2,'{"roster":{"s":"Steward","b":"Neighbor","a":"Applicant"}}','old-digest',1110);
INSERT INTO term_acceptances VALUES ('old',2,'s',1120,'old-digest',0),('old',2,'a',1120,'old-digest',0),
 ('old',2,'b',1120,'old-digest',0);
UPDATE terms SET state='ready' WHERE id='old';
UPDATE terms SET starts=1150,activated=1150,state='active' WHERE id='old';
INSERT INTO participants VALUES ('old','s',1150,NULL,NULL,0),('old','a',1150,NULL,NULL,0),('old','b',1150,NULL,NULL,0);
INSERT INTO subjects VALUES('expense','old','a','Housing','2027-01',0);
INSERT INTO needs(id,term,subject,applicant,category,period,summary,target,minimum,own,grant_amount,private,
 urgent,deadline,created_at,status,decision,veto_until)
 VALUES('old-need','old','expense','a','Housing','2027-01','Fictional',100,100,0,100,0,0,1900,1200,'insufficient','vetoed',1500);
INSERT INTO electorate(need,voter,choice) VALUES ('old-need','b','no');
INSERT INTO exercises VALUES ('old-need','old','b',1400,'Historical reason',NULL);
INSERT INTO need_events VALUES(1,'old-need','b','vetoed','',1400);
INSERT INTO ownership_entries VALUES ('old-receipt','old','','deposit',400,'old-receipt',1300);
