import importlib.util
import json
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import home_dish as h
from label_eval import CATALOG
import portion_memory as pm


def cup(name="Taza",amount=240.):
    return dict(type="vessel",product=None,name=name,amount=amount,unit="ml")


def save(state,row):
    return pm.transition(state,state["revision"],"save",row)


class Preferences(unittest.TestCase):
    def setUp(self):
        self.state=pm.transition({},None,"enable")
        self.tr=lambda zh,es: zh
        self.st=MagicMock()
        self.st.session_state={}
        self.ctx=dict(tr=self.tr,me={"uid":"a"},root=MagicMock(path="nutrition_v2/a"),db=MagicMock())
        self.req=h.Dish(dish="西红柿炒鸡蛋",eggs=3,oil_steps=(6,0),grams={"sugar":0},fraction=.5)
        self.recipe=pm.recipe_entry(h.TOMATO,self.req)

    def test_disabled_and_stale(self):
        with self.assertRaises(ValueError):
            pm.transition({},None,"save",cup())
        state=save(self.state,cup())
        with self.assertRaises(ValueError):
            pm.transition(state,self.state["revision"],"save",cup())
        self.assertIsNone(pm.transition(state,state["revision"],"erase"))
        with self.assertRaises(ValueError):
            pm.transition({},state["revision"],"save",cup())

    def test_scope(self):
        pm.ref(self.ctx)
        self.ctx["root"].collection.assert_called_once_with("portion_preferences")
        self.ctx["me"]["uid"]="b"
        self.assertEqual(pm.enabled(self.ctx,self.st),{})
        self.st.caption.assert_called_once()
        self.ctx["root"].collection.assert_called_once()

    def test_transaction(self):
        tx=self.ctx["db"].transaction.return_value
        doc=pm.ref(self.ctx)
        doc.get.return_value.to_dict.return_value=self.state
        cloud=SimpleNamespace(firestore=SimpleNamespace(transactional=lambda f:f))
        with patch.dict(sys.modules,{"google.cloud":cloud}):
            pm.change(self.ctx,self.st,self.state,"save",cup())
            tx.set.assert_called_once()
            new=tx.set.call_args.args[1]
            doc.get.return_value.to_dict.return_value=new
            pm.change(self.ctx,self.st,self.state,"erase")
            tx.delete.assert_not_called()
            pm.change(self.ctx,self.st,new,"erase")
            tx.delete.assert_called_once_with(doc)

    def test_volume(self):
        state=save(save(self.state,cup()),cup("taza",300.))
        self.assertEqual(len(state["items"]),1)
        self.assertEqual(list(pm.options(state,None,"ml").values())[0]["amount"],300.)
        for unit in ("g","serving"):
            self.assertFalse(pm.options(state,None,unit))
        key=next(iter(state["items"]))
        self.assertFalse(pm.transition(state,state["revision"],"delete",key)["items"])

    def test_invalid_amounts(self):
        for x in (True,0,-1,3001,float("nan"),float("inf"),"30"):
            with self.assertRaises(ValueError):
                save(self.state,cup(amount=x))
        with self.assertRaises(ValueError):
            save(self.state,dict(cup(),unit="g"))

    def test_limit(self):
        state=self.state
        for i in range(80):
            state=save(state,cup(str(i)))
        save(state,cup("1",100))
        with self.assertRaises(ValueError):
            save(state,cup())

    def test_label_variants(self):
        ids=list(map(pm.catalog_id,CATALOG))
        self.assertEqual(len(ids),len(set(ids)))
        for p,key in zip(CATALOG,ids):
            row=dict(type="product",product=key,unit=p.unit,amount=float(p.base),name="usual")
            state=save(self.state,row)
            self.assertTrue(pm.options(state,key,p.unit))
            for change in (dict(market="other"),dict(values=(1,2,3,4)),dict(base=999)):
                variant=SimpleNamespace(**{k:getattr(p,k) for k in ("market","title","unit","base","values","url")})
                vars(variant).update(change)
                self.assertFalse(pm.options(state,pm.catalog_id(variant),p.unit))

    def test_explicit_editable(self):
        state=save(self.state,cup())
        self.st.number_input.side_effect=lambda *a,**kw:kw["value"]+1
        for choice,expected in [(None,201.),(next(iter(state["items"])),241.)]:
            self.st.selectbox.return_value=choice
            self.assertEqual(pm.amount_input(self.ctx,self.st,state,"x","ml","ml",200,"k"),expected)
            self.assertIsNone(self.st.selectbox.call_args.kwargs["index"])

    def test_only_current_form_can_carry_an_edit(self):
        product=pm.catalog_id(CATALOG[0])
        state=save(self.state,dict(type="product",product=product,name="Test",unit="ml",amount=210.))
        self.st.selectbox.return_value=None
        self.st.number_input.side_effect=lambda *a,**kw:kw["value"]
        def render():
            return pm.amount_input(self.ctx,self.st,state,product,"ml","ml",200.,"form")
        for uid,key,revision in [("b","form",state["revision"]),("a","other",state["revision"]),
                                 ("a","form",self.state["revision"]),("a","form",state["revision"])]:
            self.st.session_state["pending_amount_edit"]=pm.token(uid,key,revision)
            expected=210. if (uid,key,revision)==("a","form",state["revision"]) else 200.
            self.assertEqual(render(),expected)
            self.assertNotIn("pending_amount_edit", self.st.session_state)

    def test_recipe(self):
        state=json.loads(json.dumps(save(self.state,self.recipe)))
        item=pm.get_item(state,pm.token("recipe",h.TOMATO))
        self.assertEqual(item["oil_steps"],[6,0])
        self.assertEqual(item["grams"],{"sugar":0})
        self.assertNotIn("fraction",item)
        for bad in (dict(fraction=.5),dict(grams={"egg":10}),dict(dish="bad"),dict(grams={"oil":3})):
            with self.assertRaises(ValueError):
                save(self.state,dict(item,**bad))

    def test_recipe_requires_choice(self):
        state=save(self.state,self.recipe)
        self.st.selectbox.return_value=h.TOMATO
        self.st.button.side_effect=lambda *a,key,**kw:key.endswith("save")
        self.st.number_input.side_effect=lambda *a,key,value,**kw:50. if key.endswith("pct") else value
        with patch.object(pm,"enabled",return_value=state),patch.object(pm,"change") as change:
            for use in (False,True):
                self.st.checkbox.side_effect=lambda label,value=False,*,key:use if "reuse" in key else label.startswith("已核对") or value
                result=h.panel(self.st,self.tr,"scope",self.ctx)
                expected=self.req if use else h.Dish(dish=self.req.dish,fraction=.5)
                self.assertEqual(result["portion"],h.preview(expected)["portion"])
                change.assert_not_called()

    def test_restore_does_not_enable(self):
        spec=importlib.util.spec_from_file_location("isolated_backup","backup.py")
        backup=importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,{"google.api_core.exceptions":SimpleNamespace(AlreadyExists=Exception)}):
            spec.loader.exec_module(backup)
        root=MagicMock()
        self.assertIn(pm.COLLECTION,backup.TREE)
        backup.restore(root,{"collections":{pm.COLLECTION:{"current":{"data":self.state}}}})
        root.collection.assert_not_called()
