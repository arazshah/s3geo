import {render,screen,waitFor} from '@testing-library/react';
import {beforeEach,expect,test,vi} from 'vitest';
import PublicApp from './PublicApp';
beforeEach(()=>{vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:false,status:401,json:async()=>({detail:{code:'unauthenticated'}})}));});
test('landing exposes canonical endpoint and honest connection instructions',()=>{
 render(<PublicApp/>);
 expect(screen.getByRole('heading',{level:1})).toHaveTextContent('تحلیل مکانی');
 expect(screen.getByDisplayValue('https://mcp.s3geo.com/mcp')).toBeVisible();
 expect(screen.getByRole('link',{name:'ورود'})).toHaveAttribute('href','/api/v1/auth/login?return_to=/account');
});
test('account handles an expired session without exposing prior account data',async()=>{
 window.history.replaceState({},'', '/account');render(<PublicApp/>);
 await waitFor(()=>expect(screen.getByText('برای مدیریت حساب وارد شوید.')).toBeVisible());
 expect(screen.queryByText('ساخت کلید شخصی')).not.toBeInTheDocument();
 window.history.replaceState({},'','/');
});
