from pathlib import Path
import json, tempfile, subprocess, sys, unittest
from zipfile import ZipFile
import hashlib

here = Path(__file__).resolve().parent
scripts = here.parent/"scripts"
class Versions(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory(dir=here)
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)
        self.out=self.root/"提交"
        self.out.mkdir()
        self.logs=self.root/"history"
        self.logs.mkdir()
        self.a=self.root/"old.txt"
        self.b=self.out/"final.txt"
        self.a.write_bytes(b"A\nB\nC\n")
        self.b.write_bytes(b"A\nB updated\nC\n")
    def cli(self,rc,*args,script='compare_versions.py'):
        p=subprocess.run([sys.executable, scripts/script,*args],capture_output=True)
        self.assertEqual(rc,p.returncode,(p.stdout,p.stderr))
        return json.loads(p.stdout)
    def test_record_and_ranges(self):
        for i in range(2):
            obj=self.cli(0,self.a,self.b,"--record",self.logs,"--reason","第二行","--decision","A 改","--decision","B 留")
            self.assertEqual(obj["difference"]["ranges"],[{"op":"replace","old":[1,2],"new":[1,2]}])
            self.assertEqual(obj,json.loads((self.logs/obj['record']).read_text(encoding='utf8')))
            self.assertNotIn('B updated',json.dumps(obj))
        self.assertEqual(len(list(self.logs.glob('*.json'))),2)
        self.assertEqual(len(list(self.out.iterdir())),1)
    def test_same_or_forbidden(self):
        self.cli(2,self.b,self.b)
        self.cli(2,self.a,self.b,'--record',self.out,'--reason','x')
        self.cli(2,self.a,self.b,'--record',self.logs)
        self.cli(2,self.a,self.b,'--record',str(self.a)+':data','--reason','x')
        self.assertEqual(len(list(self.out.iterdir())),1)
    def test_flags(self):
        self.b.write_bytes(b'')
        self.assertIn('empty_result',self.cli(1,self.a,self.b)['flags'])
        self.a.write_bytes(b'X'*5000)
        self.b.write_bytes(b'X')
        self.assertTrue(self.cli(1,self.a,self.b)['flags'])
    def test_identical_and_protected(self):
        self.b.write_bytes(self.a.read_bytes())
        self.assertFalse(self.cli(0,self.a,self.b)['changed'])
        self.assertEqual(list(self.logs.iterdir()),[])
    def test_office_parts(self):
        for p,t in [(self.a.with_suffix('.docx'),'old'),(self.b.with_suffix('.docx'),'new')]:
            with ZipFile(p,'w') as z:
                z.writestr('word/document.xml',t)
                z.writestr('word/media/image0.png',b'abc')
        diff=self.cli(0,self.a.with_suffix('.docx'),self.b.with_suffix('.docx'))
        self.assertEqual(diff['difference']['parts'],['word/document.xml'])
    def test_mixed_formats(self):
        from pypdf import PdfWriter
        from docx import Document
        from openpyxl import Workbook
        pdf=self.out/"paper.pdf"
        w=PdfWriter()
        w.add_blank_page(width=595,height=842)
        w.add_metadata({'/Author':'HiddenUser_49'})
        w.add_attachment("extra.txt",b'read')
        w.write(str(pdf))
        doc=Document()
        doc.core_properties.author='HiddenUser_49'
        doc.add_paragraph("Report")
        doc.save(self.out/'paper.docx')
        x=Workbook()
        x.create_sheet('HiddenUser_49').sheet_state='hidden'
        x.save(self.out/'values.xlsx')
        self.b.rename(self.root/'held.txt')
        def checksums():
            return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in self.out.iterdir()}
        initial=checksums()
        plan=self.root/'plan.json'
        plan.write_text(json.dumps({'required':list(initial)}))
        result=self.cli(0,self.out,plan,'--inspect-pdf','--anonymous',script='check_submission.py')
        self.assertTrue({'author_or_organization','hidden_content','pdf_attachments','pdf_descriptive_metadata'}.issubset({x['issue'] for x in result['warnings']}))
        self.assertNotIn('HiddenUser_49',json.dumps(result))
        self.assertEqual(initial,checksums())
    def test_forged_pdf(self):
        self.b.rename(self.root/'held.txt')
        (self.out/'paper.pdf').write_bytes(b"%PDF-1.4\nfake\n%%EOF\n")
        plan=self.root/'plan.json'
        plan.write_text('{"required":["paper.pdf"]}')
        result=self.cli(1,self.out,plan,'--inspect-pdf',script='check_submission.py')
        self.assertTrue(result['errors'])

if __name__=='__main__':
    unittest.main()
