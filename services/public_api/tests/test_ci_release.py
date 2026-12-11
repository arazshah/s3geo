import json,os,runpy,unittest
from unittest.mock import patch
class ReleaseTest(unittest.TestCase):
 def test_only_s3geo_is_released(self):
  calls=[]
  class Response:
   def __enter__(self):return self
   def __exit__(self,*args):pass
   def read(self):return b'{}'
  def urlopen(req,timeout):calls.append(req);return Response()
  with patch.dict(os.environ,RELEASE_SHA='a'*40,COOLIFY_TOKEN='test-only'),patch('urllib.request.urlopen',urlopen):runpy.run_path('deploy/release-coolify.py')
  self.assertEqual(len(calls),2)
  self.assertEqual(json.loads(calls[1].data)['uuid'],'wuo9zzslemzb8cwuzwx9obgy')
  self.assertEqual(json.loads(calls[0].data)['value'],'a'*40)
if __name__=='__main__':unittest.main()
