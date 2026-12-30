"""Flask integration, permission checks and rendered operational pages."""
import tempfile
import unittest
from pathlib import Path
from datetime import date, timedelta
from app import app, db, create_user
from workspaces import ROLES

class OperationsWebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        cls.addClassCleanup(app.config.update,DATABASE=app.config["DATABASE"],TESTING=app.testing)
        app.config.update(DATABASE=Path(cls.folder.name)/"seed.sqlite3",TESTING=True)
        with app.app_context():
            for role in ROLES:
                create_user(role,"test-password-123",role=role)
            db().execute("INSERT INTO assets(tag,title,category) VALUES('DEMO','Demo camera','Photography')")
            db().execute("INSERT INTO locations(asset,room,shelf) VALUES(1,'Lab A','S1')")
            db().commit()
        cls.seed=Path(app.config["DATABASE"])

    def setUp(self):
        path=self.seed.with_name("test.sqlite3")
        path.write_bytes(self.seed.read_bytes())
        app.config["DATABASE"]=path
        self.client=app.test_client()

    def use(self,role):
        with self.client.session_transaction() as state:
            state.clear()
            state.update(uid=list(ROLES).index(role)+1,csrf="test-token")

    def post(self,action,**data):
        return self.client.post("/operations/action/"+action,
            data={"csrf":"test-token",**data},follow_redirects=True)

    def test_anonymous_access_denied(self):
        for path in ("/operations","/operations/reports","/operations/reports.csv?report=loan_status"):
            self.assertEqual(self.client.get(path).status_code,403)

    def test_all_roles_can_render_their_operations_and_reports(self):
        for role in ROLES:
            self.use(role)
            response=self.client.get("/operations")
            self.assertEqual(response.status_code,200,role)
            self.assertIn("Operations hub",response.text)
            response=self.client.get("/operations/reports")
            self.assertEqual(response.status_code,200,role)
            self.assertIn("Report library",response.text)

    def test_member_cannot_create_maintenance_or_access_stocktake(self):
        self.use("member")
        self.assertEqual(self.client.get("/operations?view=stocktake").status_code,403)
        result=self.post("maintenance-schedule",asset=1,due_on=date.today().isoformat(),
            task="Inspect equipment",priority="Normal")
        self.assertEqual(result.status_code,403)

    def test_csrf_rejected_before_domain_action(self):
        self.use("member")
        response=self.client.post("/operations/action/reservation-request",data={})
        self.assertEqual(response.status_code,400)

    def test_reservation_submits_and_renders_csv(self):
        self.use("member")
        start=date.today().isoformat()
        end=(date.today()+timedelta(days=3)).isoformat()
        result=self.post("reservation-request",asset=1,starts=start,ends=end,purpose="Camera for project")
        self.assertEqual(result.status_code,200)
        self.assertIn("Camera for project",result.text)
        response=self.client.get("/operations/reports?report=reservation_status")
        self.assertEqual(response.status_code,200)
        self.assertIn("Detailed breakdown",response.text)
        export=self.client.get("/operations/reports.csv?report=reservation_status")
        self.assertEqual(export.status_code,200)
        self.assertIn("Requested",export.text)
        self.assertNotIn("Camera for project",export.text)

    def test_staff_review_and_maintenance_protection(self):
        self.use("stock")
        result=self.post("maintenance-schedule",asset=1,due_on=date.today().isoformat(),
            task="Check camera controls",priority="High")
        self.assertEqual(result.status_code,200)
        self.use("tech")
        result=self.post("maintenance-begin",id=1)
        self.assertEqual(result.status_code,200)
        self.assertIn("In progress",result.text)
        result=self.post("maintenance-complete",id=1,result="Camera controls passed")
        self.assertEqual(result.status_code,200)
        self.assertIn("Completed",result.text)

    def test_report_role_restriction(self):
        self.use("member")
        self.assertEqual(self.client.get("/operations/reports?report=asset_availability").status_code,403)
        self.assertEqual(self.client.get("/operations/reports.csv?report=asset_availability").status_code,403)
        self.assertEqual(self.client.get("/operations/reports.csv?report=unknown").status_code,400)

    def test_every_permitted_view_renders(self):
        from operations.web import VIEWS
        for view,details in VIEWS.items():
            for role in details[1]:
                self.use(role)
                response=self.client.get("/operations?view="+view)
                self.assertEqual(response.status_code,200,(view,role))
                self.assertIn(details[0],response.text)
