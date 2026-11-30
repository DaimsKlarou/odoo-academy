"""Bonne résolution de employes-deb-1."""


def _id(odoo, model, domain):
    return odoo.search_read(model, domain, ["id"], limit=1)[0]["id"]


def solve(odoo):
    yves = _id(odoo, "hr.employee", [("name", "=", "Yves Gnagne")])
    dept = odoo.call("hr.department", "create", vals_list=[{"name": "Maintenance", "manager_id": yves}])[0]
    job = odoo.call("hr.job", "create", vals_list=[{"name": "Technicien de maintenance"}])[0]
    salif = _id(odoo, "hr.employee", [("name", "=", "Salif Koffi")])
    odoo.call("hr.employee", "write", ids=[salif], vals={"department_id": dept, "job_id": job, "parent_id": yves})
    odoo.call("hr.employee", "write", ids=[_id(odoo, "hr.employee", [("name", "=", "Konan Assi")])], vals={"parent_id": yves})
    odoo.call(
        "hr.employee",
        "write",
        ids=[_id(odoo, "hr.employee", [("name", "=", "Awa Sidibé")])],
        vals={"work_email": "awa.sidibe@logistique-lagune.example"},
    )
    odoo.call("hr.employee", "write", ids=[_id(odoo, "hr.employee", [("name", "=", "Estelle Kobenan")])], vals={"active": False})
