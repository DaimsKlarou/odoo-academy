"""Bonne réalisation de recrutement-deb-1."""


def solve(odoo):
    dept = odoo.search_read("hr.department", [("name", "=", "Administration")], ["id"])[0]["id"]
    job = odoo.call(
        "hr.job", "create", vals_list=[{"name": "Comptable fournisseurs", "department_id": dept, "no_of_recruitment": 1}]
    )[0]

    def applicant(name):
        return odoo.search_read("hr.applicant", [("partner_name", "=", name)], ["id"])[0]["id"]

    aicha, kevin, mariam = applicant("Aïcha Soro"), applicant("Kévin Brou"), applicant("Mariam Cissé")
    odoo.call("hr.applicant", "write", ids=[aicha, kevin, mariam], vals={"job_id": job})

    stages = odoo.search_read("hr.recruitment.stage", [], ["id", "sequence", "hired_stage"], order="sequence")
    proposal = next(s for s in stages if s["sequence"] == 4)
    hired = next(s for s in stages if s["hired_stage"])
    odoo.call("hr.applicant", "write", ids=[aicha], vals={"stage_id": proposal["id"]})

    reason = odoo.search_read("hr.applicant.refuse.reason", [], ["id"], order="sequence", limit=1)[0]["id"]
    ctx = {"active_test": False, "default_applicant_ids": [kevin]}
    wizard = odoo.call(
        "applicant.get.refuse.reason",
        "create",
        vals_list=[{"refuse_reason_id": reason, "applicant_ids": [(6, 0, [kevin])], "send_mail": False}],
        context=ctx,
    )[0]
    odoo.call("applicant.get.refuse.reason", "action_refuse_reason_apply", ids=[wizard], context=ctx)

    odoo.call("hr.applicant", "write", ids=[aicha], vals={"stage_id": hired["id"]})
    odoo.call("hr.applicant", "create_employee_from_applicant", ids=[aicha])
